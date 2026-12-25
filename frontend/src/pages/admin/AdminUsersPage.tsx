import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../api/client';

interface AdminUserRow {
  id: string;
  email: string;
  full_name: string;
  role: 'USER' | 'ADMIN';
  is_active: boolean;
  failed_login_attempts: number;
  locked_until: string | null;
  created_at: string;
}

export const AdminUsersPage: React.FC = () => {
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [search, setSearch] = useState('');
  const [message, setMessage] = useState<string | null>(null);

  const load = () => {
    const q = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : '';
    apiFetch<{ items: AdminUserRow[] }>(`/admin/users${q}`).then((res) => setUsers(res.items));
  };

  useEffect(() => {
    load();
  }, []);

  const updateUser = async (id: string, body: Record<string, unknown>, label: string) => {
    await apiFetch(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(body) });
    setMessage(label);
    load();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">User Management</h1>
      {message && (
        <div role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
          {message}
        </div>
      )}

      <div className="flex gap-2">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && load()}
          placeholder="Search by email or name..."
          className="w-full max-w-sm rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm"
        />
        <button
          type="button"
          onClick={load}
          className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
        >
          Search
        </button>
      </div>

      <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 overflow-x-auto">
        <table className="w-full min-w-[700px] text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-600">
              <th className="py-2 pr-4">Name / Email</th>
              <th className="py-2 pr-4">Role</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2 pr-4">Failed Logins</th>
              <th className="py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="py-3 pr-4">
                  <div className="font-semibold text-slate-900">{u.full_name}</div>
                  <div className="text-xs text-slate-600">{u.email}</div>
                </td>
                <td className="py-3 pr-4">
                  <select
                    aria-label={`Role for ${u.email}`}
                    value={u.role}
                    onChange={(e) =>
                      updateUser(u.id, { role: e.target.value }, `Updated role for ${u.email}.`)
                    }
                    className="rounded-lg border border-slate-300 px-2 py-1 text-xs font-semibold"
                  >
                    <option value="USER">USER</option>
                    <option value="ADMIN">ADMIN</option>
                  </select>
                </td>
                <td className="py-3 pr-4">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      u.is_active ? 'bg-emerald-100 text-emerald-900' : 'bg-rose-100 text-rose-900'
                    }`}
                  >
                    {u.is_active ? 'Active' : 'Deactivated'}
                  </span>
                </td>
                <td className="py-3 pr-4 font-mono text-xs text-slate-700">{u.failed_login_attempts}</td>
                <td className="py-3 text-right space-x-2">
                  <button
                    type="button"
                    onClick={() =>
                      updateUser(
                        u.id,
                        { is_active: !u.is_active },
                        `${u.email} ${u.is_active ? 'deactivated' : 'activated'}.`
                      )
                    }
                    className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50"
                  >
                    {u.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      const pw = window.prompt(`Enter temporary password (8+ chars) for ${u.email}:`);
                      if (pw && pw.length >= 8) {
                        void updateUser(u.id, { new_password: pw }, `Password reset for ${u.email}.`);
                      }
                    }}
                    className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                  >
                    Reset Password
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
};
