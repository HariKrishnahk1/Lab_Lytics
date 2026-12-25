import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Edit3, Trash2 } from 'lucide-react';
import { ApiError, apiFetch } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import type { ReportSummary, ResultRow } from '../types';

export const ReportDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [report, setReport] = useState<ReportSummary | null>(null);
  const [results, setResults] = useState<ResultRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    apiFetch<{ report: ReportSummary; results: ResultRow[] }>(`/reports/${id}`)
      .then((res) => {
        setReport(res.report);
        setResults(res.results);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Unable to load report.'));
  }, [id]);

  const handleDelete = async () => {
    if (!id || !window.confirm('Delete this report and all its extracted values permanently?')) return;
    await apiFetch(`/reports/${id}`, { method: 'DELETE' });
    navigate('/reports');
  };

  if (error) {
    return (
      <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 p-4 text-rose-900">
        {error}
      </div>
    );
  }
  if (!report) {
    return <p className="text-slate-700" role="status">Loading report...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/reports" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to My Reports
          </Link>
          <h1 className="mt-2 text-2xl font-extrabold text-slate-950 sm:text-3xl">
            {report.report_type_name || report.report_type || 'Lab Report'}
          </h1>
          <p className="mt-1 text-sm text-slate-700">
            Date: {report.report_date || 'Not specified'} · File: {report.original_filename}
            {report.lab_name ? ` · Lab: ${report.lab_name}` : ''}
            {report.patient_age_display ? ` · Age (display): ${report.patient_age_display}` : ''}
            {report.patient_sex_display ? ` · Sex (display): ${report.patient_sex_display}` : ''}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link
            to={`/reports/${report.id}/verify`}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Edit3 className="h-4 w-4" aria-hidden="true" />
            Review / Edit
          </Link>
          <button
            type="button"
            onClick={handleDelete}
            className="inline-flex items-center gap-1.5 rounded-xl border border-rose-300 bg-rose-50 px-4 py-2 text-sm font-semibold text-rose-800 hover:bg-rose-100"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            Delete
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-white px-4 py-3 text-sm shadow-sm ring-1 ring-slate-200">
        <StatusBadge status={report.status} />
        {report.is_verified ? (
          <span className="inline-flex items-center gap-1 font-medium text-emerald-800">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            Verified on {report.verified_at ? new Date(report.verified_at).toLocaleString() : ''}
          </span>
        ) : (
          <span className="font-medium text-amber-800">
            Pending manual verification — unverified values are excluded from trend charts.
          </span>
        )}
      </div>

      <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-bold text-slate-950">Values Printed on This Report</h2>
        <p className="mt-1 text-xs text-slate-600">
          Status labels compare each value strictly against the reference range printed on this specific report.
        </p>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-600">
                <th className="py-2 pr-4">Test</th>
                <th className="py-2 pr-4">Value</th>
                <th className="py-2 pr-4">Unit</th>
                <th className="py-2 pr-4">Reference Range (This Report)</th>
                <th className="py-2 pr-4">Comparison</th>
                <th className="py-2 text-right">Trend</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {results.map((r) => (
                <tr key={r.id || r.canonical_name}>
                  <td className="py-3 pr-4">
                    <div className="font-semibold text-slate-900">{r.printed_test_name}</div>
                    <div className="text-xs text-slate-500">{r.canonical_name}</div>
                  </td>
                  <td className="py-3 pr-4 font-mono text-base font-bold text-slate-950">
                    {r.value_numeric !== null ? r.value_numeric : r.value_text || 'MISSING'}
                  </td>
                  <td className="py-3 pr-4 text-slate-700">{r.unit || '—'}</td>
                  <td className="py-3 pr-4 text-slate-700">
                    {r.reference_text || (
                      <span className="italic text-slate-500">
                        Reference range not provided on this report
                      </span>
                    )}
                  </td>
                  <td className="py-3 pr-4">
                    <StatusBadge status={r.range_status} />
                  </td>
                  <td className="py-3 text-right">
                    <Link
                      to={`/trends?test=${encodeURIComponent(r.canonical_name)}`}
                      className="text-sm font-semibold text-brand-700 hover:underline"
                    >
                      View trend
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
