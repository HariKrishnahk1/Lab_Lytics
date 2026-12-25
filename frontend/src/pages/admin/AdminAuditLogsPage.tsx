import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { apiFetch, downloadAuthorizedFile } from '../../api/client';

interface AuditRow {
  id: string;
  actor_role: string;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  reason: string | null;
  ip_address: string | null;
  created_at: string;
}

export const AdminAuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditRow[]>([]);
  const [actionFilter, setActionFilter] = useState('');

  const load = () => {
    const q = actionFilter.trim() ? `?action=${encodeURIComponent(actionFilter.trim())}` : '';
    apiFetch<{ items: AuditRow[] }>(`/admin/audit-logs${q}`).then((res) => setLogs(res.items));
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">Audit Log Viewer (Read-Only)</h1>
        <button
          type="button"
          onClick={() => downloadAuthorizedFile('/admin/audit-logs?export=csv', 'lablytics_audit_logs.csv')}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold hover:bg-slate-50"
        >
          <Download className="h-4 w-4" aria-hidden="true" />
          Export CSV
        </button>
      </div>

      <div className="flex gap-2">
        <input
          type="text"
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && load()}
          placeholder="Filter by action (e.g. BREAK_GLASS, LOGIN)..."
          className="w-full max-w-sm rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm"
        />
        <button type="button" onClick={load} className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
          Filter
        </button>
      </div>

      <section className="overflow-x-auto rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
        <table className="w-full min-w-[780px] text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 uppercase tracking-wider text-slate-600">
              <th className="py-2 pr-3">Time</th>
              <th className="py-2 pr-3">Role</th>
              <th className="py-2 pr-3">Action</th>
              <th className="py-2 pr-3">Resource</th>
              <th className="py-2 pr-3">Reason</th>
              <th className="py-2">IP</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.map((l) => (
              <tr key={l.id}>
                <td className="py-2.5 pr-3 text-slate-700">{new Date(l.created_at).toLocaleString()}</td>
                <td className="py-2.5 pr-3 font-semibold text-slate-800">{l.actor_role}</td>
                <td className="py-2.5 pr-3 font-mono text-brand-900">{l.action}</td>
                <td className="py-2.5 pr-3 text-slate-700">{l.resource_type}</td>
                <td className="py-2.5 pr-3 text-slate-700">{l.reason || '—'}</td>
                <td className="py-2.5 font-mono text-slate-500">{l.ip_address || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
};
