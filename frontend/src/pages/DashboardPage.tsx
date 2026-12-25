import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ArrowRight, FileCheck2, Upload } from 'lucide-react';
import { apiFetch } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import { useI18n } from '../context/I18nContext';

interface DashboardData {
  total_reports: number;
  verified_reports: number;
  pending_verification: number;
  last_upload_date: string | null;
  recent_reports: Array<{
    id: string;
    report_type: string;
    report_date: string | null;
    status: string;
    is_verified: boolean;
    created_at: string;
  }>;
}

export const DashboardPage: React.FC = () => {
  const { t } = useI18n();
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<DashboardData>('/results/dashboard')
      .then(setData)
      .catch(() => setError('Could not load dashboard summary.'));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">{t.dashboard.title}</h1>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-800"
        >
          <Upload className="h-4 w-4" aria-hidden="true" />
          Upload New Report
        </Link>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          {error}
        </div>
      )}

      <section aria-label="Summary statistics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">{t.dashboard.totalReports}</p>
          <p className="mt-2 text-3xl font-extrabold text-slate-950">{data?.total_reports ?? '—'}</p>
        </div>
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">{t.dashboard.verifiedReports}</p>
          <p className="mt-2 text-3xl font-extrabold text-emerald-800">{data?.verified_reports ?? '—'}</p>
        </div>
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">{t.dashboard.pendingVerification}</p>
          <p className="mt-2 text-3xl font-extrabold text-amber-800">{data?.pending_verification ?? '—'}</p>
        </div>
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">{t.dashboard.lastUpload}</p>
          <p className="mt-2 text-xl font-bold text-slate-950">
            {data?.last_upload_date ? new Date(data.last_upload_date).toLocaleDateString() : 'No uploads yet'}
          </p>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <Link
          to="/upload"
          className="group rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 transition hover:ring-brand-500"
        >
          <Upload className="h-6 w-6 text-brand-700" aria-hidden="true" />
          <h2 className="mt-3 text-lg font-bold text-slate-950">Upload a Report</h2>
          <p className="mt-1 text-sm text-slate-600">PDF, PNG, or JPG up to 10 MB. Verify values before saving.</p>
          <span className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-brand-700 group-hover:gap-2">
            Start upload <ArrowRight className="h-4 w-4" />
          </span>
        </Link>
        <Link
          to="/trends"
          className="group rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 transition hover:ring-brand-500"
        >
          <Activity className="h-6 w-6 text-brand-700" aria-hidden="true" />
          <h2 className="mt-3 text-lg font-bold text-slate-950">View Trends</h2>
          <p className="mt-1 text-sm text-slate-600">See how your confirmed values changed over time.</p>
          <span className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-brand-700 group-hover:gap-2">
            Open charts <ArrowRight className="h-4 w-4" />
          </span>
        </Link>
        <Link
          to="/reports"
          className="group rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 transition hover:ring-brand-500"
        >
          <FileCheck2 className="h-6 w-6 text-brand-700" aria-hidden="true" />
          <h2 className="mt-3 text-lg font-bold text-slate-950">My Reports</h2>
          <p className="mt-1 text-sm text-slate-600">Search, review, export, or delete any uploaded report.</p>
          <span className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-brand-700 group-hover:gap-2">
            Browse history <ArrowRight className="h-4 w-4" />
          </span>
        </Link>
      </section>

      <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-bold text-slate-950">{t.dashboard.recentReports}</h2>
        {!data || data.recent_reports.length === 0 ? (
          <p className="mt-4 text-sm text-slate-600">
            No reports uploaded yet. Upload your first lab report to begin tracking.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-600">
                  <th className="py-2 pr-4">Report Type</th>
                  <th className="py-2 pr-4">Report Date</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.recent_reports.map((r) => (
                  <tr key={r.id}>
                    <td className="py-3 pr-4 font-semibold text-slate-900">{r.report_type}</td>
                    <td className="py-3 pr-4 text-slate-700">
                      {r.report_date || new Date(r.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="py-3 text-right">
                      <Link
                        to={r.status === 'NEEDS_VERIFICATION' ? `/reports/${r.id}/verify` : `/reports/${r.id}`}
                        className="font-semibold text-brand-700 hover:underline"
                      >
                        {r.status === 'NEEDS_VERIFICATION' ? 'Verify values' : 'View report'}
                      </Link>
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
