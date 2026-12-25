import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Trash2, Upload } from 'lucide-react';
import { apiFetch } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import type { ReportSummary } from '../types';

export const MyReportsPage: React.FC = () => {
  const [items, setItems] = useState<ReportSummary[]>([]);
  const [search, setSearch] = useState('');
  const [reportType, setReportType] = useState('ALL');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [loading, setLoading] = useState(true);

  const loadReports = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    if (reportType !== 'ALL') params.set('report_type', reportType);
    if (dateFrom) params.set('date_from', dateFrom);
    if (dateTo) params.set('date_to', dateTo);
    apiFetch<{ items: ReportSummary[] }>(`/reports?${params.toString()}`)
      .then((res) => setItems(res.items))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadReports();
  }, [reportType, dateFrom, dateTo]);

  const handleDelete = async (id: string) => {
    if (!window.confirm('Delete this report and its encrypted file permanently?')) return;
    await apiFetch(`/reports/${id}`, { method: 'DELETE' });
    loadReports();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">My Reports</h1>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-800"
        >
          <Upload className="h-4 w-4" aria-hidden="true" />
          Upload Report
        </Link>
      </div>

      <div className="grid gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" aria-hidden="true" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadReports()}
            placeholder="Search by file name, lab, or type..."
            className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm"
            aria-label="Search reports"
          />
        </div>
        <select
          value={reportType}
          onChange={(e) => setReportType(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          aria-label="Filter by report type"
        >
          <option value="ALL">All Types</option>
          <option value="CBC">CBC</option>
          <option value="KFT">KFT</option>
          <option value="LFT">LFT</option>
          <option value="LIPID">Lipid Profile</option>
          <option value="UNKNOWN">Custom / Other</option>
        </select>
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          aria-label="Filter from date"
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
          aria-label="Filter to date"
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        />
      </div>

      <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
        {loading ? (
          <p className="text-sm text-slate-600" role="status">Loading your reports...</p>
        ) : items.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-600">No reports match your filters.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-600">
                  <th className="py-2 pr-4">File</th>
                  <th className="py-2 pr-4">Type</th>
                  <th className="py-2 pr-4">Report Date</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((r) => (
                  <tr key={r.id}>
                    <td className="py-3 pr-4 font-semibold text-slate-900">{r.original_filename}</td>
                    <td className="py-3 pr-4 text-slate-700">{r.report_type || 'UNKNOWN'}</td>
                    <td className="py-3 pr-4 text-slate-700">
                      {r.report_date || new Date(r.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="py-3 text-right space-x-3">
                      <Link
                        to={r.status === 'NEEDS_VERIFICATION' ? `/reports/${r.id}/verify` : `/reports/${r.id}`}
                        className="font-semibold text-brand-700 hover:underline"
                      >
                        {r.status === 'NEEDS_VERIFICATION' ? 'Verify' : 'Open'}
                      </Link>
                      <button
                        type="button"
                        onClick={() => handleDelete(r.id)}
                        aria-label={`Delete ${r.original_filename}`}
                        className="inline-flex items-center text-rose-700 hover:text-rose-900"
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
