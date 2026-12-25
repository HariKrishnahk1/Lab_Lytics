import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Plus, Trash2 } from 'lucide-react';
import { ApiError, apiFetch, fetchAuthorizedBlob } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import type { ExtractionDraftResponse, ResultRow } from '../types';

export const VerifyExtractionPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [draft, setDraft] = useState<ExtractionDraftResponse | null>(null);
  const [rows, setRows] = useState<ResultRow[]>([]);
  const [reportTypeCode, setReportTypeCode] = useState('AUTO');
  const [reportDate, setReportDate] = useState('');
  const [labName, setLabName] = useState('');
  const [ageDisplay, setAgeDisplay] = useState('');
  const [sexDisplay, setSexDisplay] = useState('');
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [pageNum, setPageNum] = useState(1);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    apiFetch<ExtractionDraftResponse>(`/reports/${id}/extraction`)
      .then((res) => {
        setDraft(res);
        setRows(res.rows);
        setReportTypeCode(res.report.report_type || 'UNKNOWN');
        setReportDate(res.report.report_date || '');
        setLabName(res.report.lab_name || '');
        setAgeDisplay(res.report.patient_age_display || '');
        setSexDisplay(res.report.patient_sex_display || '');
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Unable to load extraction draft.'));
  }, [id]);

  useEffect(() => {
    if (!id || !draft) return;
    let activeUrl: string | null = null;
    fetchAuthorizedBlob(`/reports/${id}/preview?page=${pageNum}`)
      .then((url) => {
        activeUrl = url;
        setPreviewUrl(url);
      })
      .catch(() => setPreviewUrl(null));
    return () => {
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [id, draft, pageNum]);

  const updateRow = (idx: number, patch: Partial<ResultRow>) => {
    setRows((prev) =>
      prev.map((row, i) => {
        if (i !== idx) return row;
        const next = { ...row, ...patch };
        if (patch.printed_test_name !== undefined && !row.id) {
          next.canonical_name = patch.printed_test_name.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
        }
        return next;
      })
    );
  };

  const addBlankRow = () => {
    setRows((prev) => [
      ...prev,
      {
        canonical_name: '',
        printed_test_name: '',
        value_numeric: null,
        value_text: null,
        unit: '',
        reference_low: null,
        reference_high: null,
        reference_text: null,
        range_status: 'NO_RANGE_PROVIDED',
        source_page: pageNum,
        confidence: 1.0,
        field_status: 'NEEDS_REVIEW',
      },
    ]);
  };

  const handleConfirm = async () => {
    if (!id) return;
    setError(null);
    const cleanedRows = rows
      .filter((r) => r.printed_test_name.trim().length > 0)
      .map((r) => ({
        ...r,
        canonical_name: r.canonical_name.trim() || r.printed_test_name.toLowerCase().replace(/[^a-z0-9]+/g, '_'),
        value_text: r.value_numeric !== null ? String(r.value_numeric) : r.value_text,
      }));
    if (cleanedRows.length === 0) {
      setError('Please include at least one test row before confirming.');
      return;
    }
    setSaving(true);
    try {
      await apiFetch(`/reports/${id}/extraction/verify`, {
        method: 'PUT',
        body: JSON.stringify({
          report_type_code: reportTypeCode,
          report_date: reportDate || null,
          lab_name: labName || null,
          patient_age_display: ageDisplay || null,
          patient_sex_display: sexDisplay || null,
          rows: cleanedRows,
        }),
      });
      navigate(`/reports/${id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to save verified values.');
    } finally {
      setSaving(false);
    }
  };

  if (!draft) {
    return (
      <div className="p-6 text-slate-700" role="status">
        {error ? <p className="text-rose-700">{error}</p> : 'Loading report extraction...'}
      </div>
    );
  }

  const warnings = draft.extraction_run?.quality_metrics?.warnings || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">
            Verify Extracted Values
          </h1>
          <p className="mt-1 text-sm text-slate-700">
            Compare each row against the original page on the left. Nothing is confirmed until you click <strong>Confirm &amp; Save</strong>.
          </p>
        </div>
        <button
          type="button"
          onClick={handleConfirm}
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-xl bg-brand-700 px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-brand-800 disabled:opacity-60"
        >
          <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
          {saving ? 'Saving...' : 'Confirm & Save'}
        </button>
      </div>

      {warnings.length > 0 && (
        <div role="alert" className="space-y-1 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
          {warnings.map((w, i) => (
            <p key={i} className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          {error}
        </div>
      )}

      <div className="grid gap-4 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label htmlFor="rtype" className="block text-xs font-semibold uppercase text-slate-600">
            Report Type
          </label>
          <select
            id="rtype"
            value={reportTypeCode}
            onChange={(e) => setReportTypeCode(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
          >
            <option value="CBC">CBC</option>
            <option value="KFT">KFT</option>
            <option value="LFT">LFT</option>
            <option value="LIPID">Lipid Profile</option>
            <option value="UNKNOWN">Other / Custom</option>
          </select>
        </div>
        <div>
          <label htmlFor="rdate" className="block text-xs font-semibold uppercase text-slate-600">
            Report Date
          </label>
          <input
            id="rdate"
            type="date"
            value={reportDate}
            onChange={(e) => setReportDate(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="labname" className="block text-xs font-semibold uppercase text-slate-600">
            Lab Name
          </label>
          <input
            id="labname"
            type="text"
            value={labName}
            onChange={(e) => setLabName(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="age-disp" className="block text-xs font-semibold uppercase text-slate-600">
            Age (Display Only)
          </label>
          <input
            id="age-disp"
            type="text"
            value={ageDisplay}
            onChange={(e) => setAgeDisplay(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="sex-disp" className="block text-xs font-semibold uppercase text-slate-600">
            Sex (Display Only)
          </label>
          <input
            id="sex-disp"
            type="text"
            value={sexDisplay}
            onChange={(e) => setSexDisplay(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
          />
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-12">
        {/* Left: Original document preview */}
        <section
          aria-label="Original report page preview"
          className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 xl:col-span-5"
        >
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900">
              Original Report (Page {pageNum} of {draft.report.page_count})
            </h2>
            {draft.report.page_count > 1 && (
              <div className="flex gap-1.5">
                <button
                  type="button"
                  disabled={pageNum <= 1}
                  onClick={() => setPageNum((p) => Math.max(1, p - 1))}
                  className="rounded-md border border-slate-300 px-2 py-1 text-xs font-semibold disabled:opacity-50"
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={pageNum >= draft.report.page_count}
                  onClick={() => setPageNum((p) => Math.min(draft.report.page_count, p + 1))}
                  className="rounded-md border border-slate-300 px-2 py-1 text-xs font-semibold disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            )}
          </div>
          {previewUrl ? (
            <img
              src={previewUrl}
              alt={`Uploaded lab report page ${pageNum}`}
              className="max-h-[640px] w-full rounded-lg border border-slate-200 object-contain bg-slate-100"
            />
          ) : (
            <div className="flex h-64 items-center justify-center rounded-lg bg-slate-100 text-sm text-slate-600">
              Preview unavailable for this file.
            </div>
          )}
          <p className="mt-2 text-xs text-slate-500">
            Method: {draft.extraction_run?.extraction_method || 'unknown'} · Parser:{' '}
            {draft.extraction_run?.parser_name || 'generic'} v{draft.extraction_run?.parser_version || '1.0.0'}
          </p>
        </section>

        {/* Right: Editable extracted table */}
        <section
          aria-label="Editable extracted values"
          className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 xl:col-span-7"
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900">
              Extracted Rows ({rows.length})
            </h2>
            <button
              type="button"
              onClick={addBlankRow}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add Row
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[660px] text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-600">
                  <th className="py-2 pr-2">Test Name</th>
                  <th className="py-2 pr-2">Value</th>
                  <th className="py-2 pr-2">Unit</th>
                  <th className="py-2 pr-2">Ref Low</th>
                  <th className="py-2 pr-2">Ref High</th>
                  <th className="py-2 pr-2">Conf.</th>
                  <th className="py-2 pr-2">Status</th>
                  <th className="py-2 text-right">Del</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((row, idx) => (
                  <tr key={row.id || `new-${idx}`}>
                    <td className="py-2 pr-2">
                      <input
                        aria-label={`Test name row ${idx + 1}`}
                        type="text"
                        value={row.printed_test_name}
                        onChange={(e) => updateRow(idx, { printed_test_name: e.target.value })}
                        className="w-36 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                      />
                    </td>
                    <td className="py-2 pr-2">
                      <input
                        aria-label={`Value row ${idx + 1}`}
                        type="number"
                        step="any"
                        value={row.value_numeric ?? ''}
                        placeholder="Missing"
                        onChange={(e) =>
                          updateRow(idx, {
                            value_numeric: e.target.value === '' ? null : Number(e.target.value),
                          })
                        }
                        className="w-20 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                      />
                    </td>
                    <td className="py-2 pr-2">
                      <input
                        aria-label={`Unit row ${idx + 1}`}
                        type="text"
                        value={row.unit || ''}
                        onChange={(e) => updateRow(idx, { unit: e.target.value || null })}
                        className="w-20 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                      />
                    </td>
                    <td className="py-2 pr-2">
                      <input
                        aria-label={`Reference low row ${idx + 1}`}
                        type="number"
                        step="any"
                        value={row.reference_low ?? ''}
                        onChange={(e) =>
                          updateRow(idx, {
                            reference_low: e.target.value === '' ? null : Number(e.target.value),
                          })
                        }
                        className="w-20 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                      />
                    </td>
                    <td className="py-2 pr-2">
                      <input
                        aria-label={`Reference high row ${idx + 1}`}
                        type="number"
                        step="any"
                        value={row.reference_high ?? ''}
                        onChange={(e) =>
                          updateRow(idx, {
                            reference_high: e.target.value === '' ? null : Number(e.target.value),
                          })
                        }
                        className="w-20 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                      />
                    </td>
                    <td className="py-2 pr-2 font-mono text-xs text-slate-700">
                      {Math.round((row.confidence || 0) * 100)}%
                    </td>
                    <td className="py-2 pr-2">
                      <StatusBadge status={row.field_status} />
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => setRows((prev) => prev.filter((_, i) => i !== idx))}
                        aria-label={`Delete row ${idx + 1}`}
                        className="rounded-md p-1.5 text-rose-700 hover:bg-rose-50"
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                ))}
                {rows.length === 0 && (
                  <tr>
                    <td colSpan={8} className="py-8 text-center text-sm text-slate-600">
                      No rows extracted automatically. Click <strong>Add Row</strong> to enter values from the report manually.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Leave reference range blank if not printed on your report — LABLYTICS will never fill in a global default range.
          </p>
        </section>
      </div>
    </div>
  );
};
