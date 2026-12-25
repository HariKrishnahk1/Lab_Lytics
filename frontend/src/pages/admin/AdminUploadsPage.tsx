import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../api/client';
import { StatusBadge } from '../../components/StatusBadge';

interface UploadMeta {
  id: string;
  user_id: string;
  mime_type: string;
  file_extension: string;
  file_size_bytes: number;
  page_count: number;
  status: string;
  error_code: string | null;
  malware_scan_status: string;
  report_type: string | null;
  created_at: string;
}

export const AdminUploadsPage: React.FC = () => {
  const [items, setItems] = useState<UploadMeta[]>([]);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [privacyNote, setPrivacyNote] = useState('');

  useEffect(() => {
    const q = statusFilter !== 'ALL' ? `?status=${encodeURIComponent(statusFilter)}` : '';
    apiFetch<{ items: UploadMeta[]; privacy_note: string }>(`/admin/uploads${q}`).then((res) => {
      setItems(res.items);
      setPrivacyNote(res.privacy_note);
    });
  }, [statusFilter]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">Upload Queue &amp; Failures</h1>
        <p className="mt-1 text-sm text-slate-600">{privacyNote}</p>
      </div>

      <select
        value={statusFilter}
        onChange={(e) => setStatusFilter(e.target.value)}
        aria-label="Filter upload status"
        className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium"
      >
        <option value="ALL">All Statuses</option>
        <option value="PROCESSING">Processing</option>
        <option value="NEEDS_VERIFICATION">Needs Verification</option>
        <option value="VERIFIED">Verified</option>
        <option value="FAILED">Failed</option>
      </select>

      <section className="overflow-x-auto rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
        <table className="w-full min-w-[740px] text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-600">
              <th className="py-2 pr-4">Timestamp</th>
              <th className="py-2 pr-4">Type</th>
              <th className="py-2 pr-4">Size</th>
              <th className="py-2 pr-4">Pages</th>
              <th className="py-2 pr-4">Scan</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2">Error Code</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((u) => (
              <tr key={u.id}>
                <td className="py-2.5 pr-4 text-xs text-slate-700">{new Date(u.created_at).toLocaleString()}</td>
                <td className="py-2.5 pr-4 font-mono text-xs text-slate-800">{u.file_extension.toUpperCase()}</td>
                <td className="py-2.5 pr-4 text-xs text-slate-700">{(u.file_size_bytes / 1024).toFixed(1)} KB</td>
                <td className="py-2.5 pr-4 text-xs text-slate-700">{u.page_count}</td>
                <td className="py-2.5 pr-4 font-mono text-xs text-emerald-800">{u.malware_scan_status}</td>
                <td className="py-2.5 pr-4"><StatusBadge status={u.status} /></td>
                <td className="py-2.5 font-mono text-xs text-rose-800">{u.error_code || '—'}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr>
                <td colSpan={7} className="py-6 text-center text-slate-600">No uploads found.</td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
};
