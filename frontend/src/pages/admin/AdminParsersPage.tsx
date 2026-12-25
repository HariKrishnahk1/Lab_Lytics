import React, { useEffect, useState } from 'react';
import { ApiError, apiFetch } from '../../api/client';

interface ParserEntry {
  id: number;
  code: string;
  name: string;
  parser_version: string;
  tests: Array<{
    id: number;
    canonical_name: string;
    display_name: string;
    standard_unit: string;
    synonyms: Array<{ id: number; synonym: string; source_version: string }>;
  }>;
}

interface ChangeLog {
  id: number;
  report_type_code: string;
  parser_version: string;
  change_summary: string;
  created_at: string;
}

export const AdminParsersPage: React.FC = () => {
  const [parsers, setParsers] = useState<ParserEntry[]>([]);
  const [history, setHistory] = useState<ChangeLog[]>([]);
  const [selectedTestId, setSelectedTestId] = useState<string>('');
  const [synonym, setSynonym] = useState('');
  const [version, setVersion] = useState('1.1.0');
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    apiFetch<{ parsers: ParserEntry[]; change_history: ChangeLog[] }>('/admin/parsers').then((res) => {
      setParsers(res.parsers);
      setHistory(res.change_history);
      if (!selectedTestId && res.parsers[0]?.tests[0]) {
        setSelectedTestId(String(res.parsers[0].tests[0].id));
      }
    });
  };

  useEffect(() => {
    load();
  }, []);

  const handleAddSynonym = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    try {
      await apiFetch('/admin/parsers/synonyms', {
        method: 'POST',
        body: JSON.stringify({
          canonical_test_id: Number(selectedTestId),
          synonym,
          parser_version: version,
        }),
      });
      setSynonym('');
      setMessage('Synonym added and recorded in parser change history.');
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to add synonym.');
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">Parser &amp; Synonym Manager</h1>
      {message && <div role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">{message}</div>}
      {error && <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-2.5 text-sm text-rose-900">{error}</div>}

      <form onSubmit={handleAddSynonym} className="grid gap-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 sm:grid-cols-4">
        <select
          value={selectedTestId}
          onChange={(e) => setSelectedTestId(e.target.value)}
          aria-label="Canonical test"
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        >
          {parsers.map((p) => (
            <optgroup key={p.code} label={`${p.code} (v${p.parser_version})`}>
              {p.tests.map((t) => (
                <option key={t.id} value={t.id}>{t.display_name}</option>
              ))}
            </optgroup>
          ))}
        </select>
        <input
          type="text"
          required
          value={synonym}
          onChange={(e) => setSynonym(e.target.value)}
          placeholder="New synonym (e.g. Hgb-Total)"
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          type="text"
          required
          value={version}
          onChange={(e) => setVersion(e.target.value)}
          placeholder="Version (e.g. 1.1.0)"
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        />
        <button type="submit" className="rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800">
          Add Synonym
        </button>
      </form>

      <div className="grid gap-6 lg:grid-cols-2">
        {parsers.map((p) => (
          <section key={p.code} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-950">{p.code} — {p.name}</h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-mono font-semibold text-slate-700">
                v{p.parser_version}
              </span>
            </div>
            <ul className="mt-3 space-y-2 text-sm">
              {p.tests.slice(0, 6).map((t) => (
                <li key={t.id} className="rounded-lg bg-slate-50 p-2.5">
                  <div className="font-semibold text-slate-900">
                    {t.display_name} <span className="text-xs font-normal text-slate-500">({t.standard_unit})</span>
                  </div>
                  <div className="mt-1 text-xs text-slate-600">
                    {t.synonyms.map((s) => s.synonym).join(', ')}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>

      <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-base font-bold text-slate-950">Change History</h2>
        {history.length === 0 ? (
          <p className="mt-2 text-sm text-slate-600">No admin changes recorded yet.</p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-100 text-sm">
            {history.map((h) => (
              <li key={h.id} className="py-2">
                <span className="font-mono text-xs font-bold text-brand-800">{h.report_type_code} v{h.parser_version}</span>{' '}
                — {h.change_summary}{' '}
                <span className="text-xs text-slate-500">({new Date(h.created_at).toLocaleString()})</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};
