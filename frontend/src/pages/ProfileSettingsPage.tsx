import React, { useState } from 'react';
import { Download } from 'lucide-react';
import { ApiError, apiFetch, downloadAuthorizedFile } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../context/I18nContext';

export const ProfileSettingsPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const { lang, setLang } = useI18n();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    try {
      await apiFetch('/auth/me', {
        method: 'PUT',
        body: JSON.stringify({ full_name: fullName, preferred_language: lang }),
      });
      await refreshUser();
      setMessage('Profile preferences saved.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to save profile.');
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    try {
      await apiFetch('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setCurrentPassword('');
      setNewPassword('');
      setMessage('Password updated successfully.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to change password.');
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">Profile &amp; Settings</h1>

      {message && (
        <div role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          {message}
        </div>
      )}
      {error && (
        <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          {error}
        </div>
      )}

      <form onSubmit={handleProfileSave} className="space-y-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-bold text-slate-950">Account &amp; Language</h2>
        <div>
          <label htmlFor="profile-email" className="block text-sm font-semibold text-slate-700">Email</label>
          <input
            id="profile-email"
            type="email"
            disabled
            value={user?.email || ''}
            className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2.5 text-sm text-slate-600"
          />
        </div>
        <div>
          <label htmlFor="profile-name" className="block text-sm font-semibold text-slate-800">Full Name</label>
          <input
            id="profile-name"
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label htmlFor="profile-lang" className="block text-sm font-semibold text-slate-800">Interface Language</label>
          <select
            id="profile-lang"
            value={lang}
            onChange={(e) => setLang(e.target.value as 'en' | 'ta')}
            className="mt-1 w-full max-w-xs rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          >
            <option value="en">English (Default)</option>
            <option value="ta">தமிழ் (Tamil — preview scaffold)</option>
          </select>
        </div>
        <button type="submit" className="rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800">
          Save Preferences
        </button>
      </form>

      <form onSubmit={handlePasswordChange} className="space-y-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-bold text-slate-950">Change Password</h2>
        <div>
          <label htmlFor="cur-pw" className="block text-sm font-semibold text-slate-800">Current Password</label>
          <input
            id="cur-pw"
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label htmlFor="new-pw" className="block text-sm font-semibold text-slate-800">New Password (8+ characters)</label>
          <input
            id="new-pw"
            type="password"
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>
        <button type="submit" className="rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800">
          Update Password
        </button>
      </form>

      <section className="space-y-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-bold text-slate-950">Export Your Confirmed Data</h2>
        <p className="text-sm text-slate-700">
          Every exported CSV and PDF includes the LABLYTICS non-diagnostic disclaimer and only your confirmed reports.
        </p>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => downloadAuthorizedFile('/reports/export?format=csv', 'lablytics_lab_history.csv')}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Export CSV
          </button>
          <button
            type="button"
            onClick={() => downloadAuthorizedFile('/reports/export?format=pdf', 'lablytics_lab_history.pdf')}
            className="inline-flex items-center gap-2 rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-800"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Export PDF
          </button>
        </div>
      </section>
    </div>
  );
};
