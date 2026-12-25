import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../api/client';

interface SettingsMap {
  max_upload_size_mb: number;
  max_pdf_pages: number;
  allowed_formats: string[];
  ocr_confidence_threshold: number;
  trend_stability_threshold_pct: number;
  ml_min_samples: number;
}

export const AdminSettingsPage: React.FC = () => {
  const [form, setForm] = useState<SettingsMap | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ settings: SettingsMap }>('/admin/settings').then((res) => setForm(res.settings));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    setMessage(null);
    await apiFetch('/admin/settings', {
      method: 'PUT',
      body: JSON.stringify(form),
    });
    setMessage('System settings saved and audit logged.');
  };

  if (!form) return <p className="text-slate-600">Loading settings...</p>;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">System Settings</h1>
      {message && (
        <div role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          {message}
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <div>
          <label htmlFor="s-max-mb" className="block text-sm font-semibold text-slate-800">Max Upload Size (MB)</label>
          <input
            id="s-max-mb"
            type="number"
            min={1}
            max={50}
            value={form.max_upload_size_mb}
            onChange={(e) => setForm({ ...form, max_upload_size_mb: Number(e.target.value) })}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="s-max-pages" className="block text-sm font-semibold text-slate-800">Max PDF Pages</label>
          <input
            id="s-max-pages"
            type="number"
            min={1}
            max={50}
            value={form.max_pdf_pages}
            onChange={(e) => setForm({ ...form, max_pdf_pages: Number(e.target.value) })}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="s-conf" className="block text-sm font-semibold text-slate-800">
            OCR Confidence Threshold (0.10 – 1.00)
          </label>
          <input
            id="s-conf"
            type="number"
            step="0.05"
            min={0.1}
            max={1}
            value={form.ocr_confidence_threshold}
            onChange={(e) => setForm({ ...form, ocr_confidence_threshold: Number(e.target.value) })}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="s-stab" className="block text-sm font-semibold text-slate-800">
            Trend Stability Threshold (%)
          </label>
          <input
            id="s-stab"
            type="number"
            step="0.5"
            min={0.1}
            max={50}
            value={form.trend_stability_threshold_pct}
            onChange={(e) => setForm({ ...form, trend_stability_threshold_pct: Number(e.target.value) })}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="s-ml" className="block text-sm font-semibold text-slate-800">
            ML Minimum Samples (Isolation Forest)
          </label>
          <input
            id="s-ml"
            type="number"
            min={3}
            max={50}
            value={form.ml_min_samples}
            onChange={(e) => setForm({ ...form, ml_min_samples: Number(e.target.value) })}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
          />
        </div>
        <button type="submit" className="rounded-xl bg-brand-700 px-6 py-2.5 text-sm font-semibold text-white hover:bg-brand-800">
          Save Settings
        </button>
      </form>
    </div>
  );
};
