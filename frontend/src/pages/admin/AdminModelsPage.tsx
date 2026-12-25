import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../api/client';

interface MLModelRow {
  id: string;
  name: string;
  version: string;
  model_type: string;
  training_data_source: string;
  sample_count: number;
  metrics: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
}

export const AdminModelsPage: React.FC = () => {
  const [models, setModels] = useState<MLModelRow[]>([]);
  const [modelCard, setModelCard] = useState('');
  const [note, setNote] = useState('');
  const [training, setTraining] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const load = () => {
    apiFetch<{ models: MLModelRow[]; model_card_markdown: string; note: string }>('/admin/models').then((res) => {
      setModels(res.models);
      setModelCard(res.model_card_markdown);
      setNote(res.note);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const handleRetrain = async () => {
    const ok = window.confirm(
      'Retrain the demonstration Isolation Forest model on SYNTHETIC data only? This does not use real patient data.'
    );
    if (!ok) return;
    setTraining(true);
    try {
      const res = await apiFetch<{ message: string }>('/admin/models/retrain', {
        method: 'POST',
        body: JSON.stringify({ confirm: true, n_samples: 400, training_data_source: 'synthetic' }),
      });
      setMessage(res.message);
      load();
    } finally {
      setTraining(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">ML Model Management</h1>
          <p className="mt-1 text-sm text-slate-600">{note}</p>
        </div>
        <button
          type="button"
          onClick={handleRetrain}
          disabled={training}
          className="rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
        >
          {training ? 'Training...' : 'Retrain Synthetic Demo Model'}
        </button>
      </div>

      {message && (
        <div role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          {message}
        </div>
      )}

      <section className="overflow-x-auto rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-600">
              <th className="py-2 pr-4">Version</th>
              <th className="py-2 pr-4">Type</th>
              <th className="py-2 pr-4">Data Source</th>
              <th className="py-2 pr-4">Samples</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2">Trained At</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {models.map((m) => (
              <tr key={m.id}>
                <td className="py-2.5 pr-4 font-mono font-semibold text-slate-900">{m.version}</td>
                <td className="py-2.5 pr-4 text-slate-700">{m.model_type}</td>
                <td className="py-2.5 pr-4 uppercase text-xs font-semibold text-slate-700">{m.training_data_source}</td>
                <td className="py-2.5 pr-4 text-slate-700">{m.sample_count}</td>
                <td className="py-2.5 pr-4">
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${m.is_active ? 'bg-emerald-100 text-emerald-900' : 'bg-slate-100 text-slate-600'}`}>
                    {m.is_active ? 'Active' : 'Archived'}
                  </span>
                </td>
                <td className="py-2.5 text-xs text-slate-600">{new Date(m.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-bold text-slate-950">Model Card</h2>
        <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap rounded-xl bg-slate-50 p-4 font-sans text-sm leading-relaxed text-slate-800 ring-1 ring-slate-200">
          {modelCard || 'Model card not found.'}
        </pre>
      </section>
    </div>
  );
};
