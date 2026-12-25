import React, { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiFetch } from '../../api/client';

interface AdminStats {
  total_users: number;
  total_uploads: number;
  ocr_success_rate_pct: number;
  needs_review_rate_pct: number;
  uploads_per_day: Array<{ date: string; count: number }>;
  failed_upload_reasons: Record<string, number>;
  privacy_note: string;
}

export const AdminDashboardPage: React.FC = () => {
  const [stats, setStats] = useState<AdminStats | null>(null);

  useEffect(() => {
    apiFetch<AdminStats>('/admin/dashboard').then(setStats);
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">Admin Dashboard</h1>
        <p className="mt-1 text-sm text-slate-600">
          {stats?.privacy_note || 'Aggregated system metrics only. No patient report content is shown.'}
        </p>
      </div>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">Total Users</p>
          <p className="mt-2 text-3xl font-extrabold text-slate-950">{stats?.total_users ?? '—'}</p>
        </div>
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">Total Uploads</p>
          <p className="mt-2 text-3xl font-extrabold text-slate-950">{stats?.total_uploads ?? '—'}</p>
        </div>
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">OCR Success Rate</p>
          <p className="mt-2 text-3xl font-extrabold text-emerald-800">
            {stats ? `${stats.ocr_success_rate_pct}%` : '—'}
          </p>
        </div>
        <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm font-medium text-slate-600">NEEDS_REVIEW Rate</p>
          <p className="mt-2 text-3xl font-extrabold text-amber-800">
            {stats ? `${stats.needs_review_rate_pct}%` : '—'}
          </p>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 lg:col-span-2">
          <h2 className="text-base font-bold text-slate-950">Uploads Per Day (Last 14 Active Days)</h2>
          <div className="mt-4 h-64">
            {stats && stats.uploads_per_day.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.uploads_per_day}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0f766e" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <p className="py-12 text-center text-sm text-slate-500">No uploads recorded yet.</p>
            )}
          </div>
        </section>

        <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <h2 className="text-base font-bold text-slate-950">Failed Upload Reasons</h2>
          {stats && Object.keys(stats.failed_upload_reasons).length > 0 ? (
            <ul className="mt-4 space-y-2 text-sm">
              {Object.entries(stats.failed_upload_reasons).map(([code, count]) => (
                <li key={code} className="flex justify-between rounded-lg bg-slate-50 px-3 py-2">
                  <span className="font-mono text-xs text-slate-800">{code}</span>
                  <span className="font-bold text-slate-950">{count}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-slate-600">No failed uploads recorded.</p>
          )}
        </section>
      </div>
    </div>
  );
};
