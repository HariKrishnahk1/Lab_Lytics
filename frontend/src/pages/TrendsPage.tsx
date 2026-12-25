import React, { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertCircle, ArrowDownRight, ArrowUpRight, Info, Minus } from 'lucide-react';
import { apiFetch } from '../api/client';
import type { CatalogGroup, TrendPoint, TrendResponse } from '../types';

interface ChartDatum extends TrendPoint {
  refBand: [number, number] | null;
}

const ChangeBadge: React.FC<{ dir: TrendResponse['change_indicator']; pct: number | null }> = ({ dir, pct }) => {
  if (dir === 'increased') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-sm font-semibold text-amber-900">
        <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
        Increased {pct !== null ? `(+${pct}%)` : ''}
      </span>
    );
  }
  if (dir === 'decreased') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-3 py-1 text-sm font-semibold text-sky-900">
        <ArrowDownRight className="h-4 w-4" aria-hidden="true" />
        Decreased {pct !== null ? `(${pct}%)` : ''}
      </span>
    );
  }
  if (dir === 'stable') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-sm font-semibold text-emerald-900">
        <Minus className="h-4 w-4" aria-hidden="true" />
        Stable {pct !== null ? `(${pct}%)` : ''}
      </span>
    );
  }
  return null;
};

export const TrendsPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [groups, setGroups] = useState<CatalogGroup[]>([]);
  const [selectedTest, setSelectedTest] = useState<string>(searchParams.get('test') || 'hemoglobin');
  const [trend, setTrend] = useState<TrendResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiFetch<{ groups: CatalogGroup[] }>('/results/catalog').then((res) => {
      setGroups(res.groups);
      if (!searchParams.get('test')) {
        // Pick first test with confirmed data if available
        for (const g of res.groups) {
          const hit = g.tests.find((t) => t.confirmed_count > 0);
          if (hit) {
            setSelectedTest(hit.canonical_name);
            break;
          }
        }
      }
    });
  }, []);

  useEffect(() => {
    if (!selectedTest) return;
    setLoading(true);
    setSearchParams({ test: selectedTest }, { replace: true });
    apiFetch<TrendResponse>(`/results/trends?test=${encodeURIComponent(selectedTest)}`)
      .then(setTrend)
      .finally(() => setLoading(false));
  }, [selectedTest]);

  const chartData: ChartDatum[] = useMemo(() => {
    if (!trend) return [];
    return trend.points.map((p) => ({
      ...p,
      refBand:
        p.reference_low !== null && p.reference_high !== null
          ? [p.reference_low, p.reference_high]
          : null,
    }));
  }, [trend]);

  const renderDot = (props: { cx?: number; cy?: number; payload?: ChartDatum }) => {
    const { cx, cy, payload } = props;
    if (cx === undefined || cy === undefined || !payload || payload.value === null) {
      return <g />;
    }
    if (payload.is_outlier) {
      return (
        <circle
          key={`out-${payload.upload_id}`}
          cx={cx}
          cy={cy}
          r={7}
          fill="#d97706"
          stroke="#78350f"
          strokeWidth={2}
        />
      );
    }
    return (
      <circle
        key={`pt-${payload.upload_id}`}
        cx={cx}
        cy={cy}
        r={5}
        fill="#0f766e"
        stroke="#ffffff"
        strokeWidth={2}
      />
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">Value Trends</h1>
          <p className="mt-1 text-sm text-slate-700">
            Compares your confirmed reports only. Shaded bands show each report&apos;s own printed reference range. Missing reports stay blank gaps.
          </p>
        </div>

        <div className="min-w-[260px]">
          <label htmlFor="trend-test-select" className="block text-xs font-bold uppercase tracking-wide text-slate-600">
            Select Test
          </label>
          <select
            id="trend-test-select"
            value={selectedTest}
            onChange={(e) => setSelectedTest(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-900"
          >
            {groups.map((g) => (
              <optgroup key={g.report_type_code} label={`${g.report_type_code} — ${g.report_type_name}`}>
                {g.tests.map((t) => (
                  <option key={t.canonical_name} value={t.canonical_name}>
                    {t.display_name} ({t.confirmed_count} confirmed)
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </div>
      </div>

      {loading && <p className="text-slate-600" role="status">Loading trend chart...</p>}

      {trend && !loading && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
            <div>
              <h2 className="text-xl font-bold text-slate-950">
                {trend.display_name}{' '}
                {trend.unit && <span className="text-base font-normal text-slate-600">({trend.unit})</span>}
              </h2>
              <p className="mt-1 text-sm text-slate-700">
                Confirmed compatible reports: <strong>{trend.compatible_report_count}</strong>
              </p>
            </div>
            <ChangeBadge dir={trend.change_indicator} pct={trend.change_percent} />
          </div>

          {trend.unit_mismatch_detected && (
            <div role="alert" className="flex items-start gap-2 rounded-xl border border-amber-400 bg-amber-50 p-4 text-sm text-amber-950">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
              <p>
                <strong>UNIT_MISMATCH detected:</strong> One or more reports use a unit without an explicit conversion entry. Those values are shown in the table below but excluded from the chart line.
              </p>
            </div>
          )}

          {!trend.has_trend ? (
            <div className="rounded-2xl bg-white p-10 text-center shadow-sm ring-1 ring-slate-200">
              <p className="text-lg font-bold text-slate-900">
                {trend.trend_message || 'Upload another report to see trends.'}
              </p>
              <p className="mt-2 text-sm text-slate-600">
                At least 2 confirmed reports containing {trend.display_name} with compatible units are needed to draw a trend chart.
              </p>
            </div>
          ) : (
            <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                <span>Teal line: your verified values (breaks on missing reports)</span>
                <span>Amber dot: statistical outlier compared with your previous values</span>
              </div>
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={chartData} margin={{ top: 12, right: 24, left: 8, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 12, fill: '#334155' }} />
                    <YAxis tick={{ fontSize: 12, fill: '#334155' }} domain={['auto', 'auto']} />
                    <Tooltip
                      contentStyle={{ borderRadius: '12px', border: '1px solid #cbd5e1', fontSize: '13px' }}
                      formatter={(val: unknown, name: string) => {
                        if (name === 'refBand' && Array.isArray(val)) {
                          return [`${val[0]} – ${val[1]} ${trend.unit || ''}`, 'Report ref. range'];
                        }
                        return [`${val ?? 'Missing'} ${trend.unit || ''}`, 'Your value'];
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="refBand"
                      stroke="none"
                      fill="#99f6e4"
                      fillOpacity={0.35}
                      connectNulls={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="linear"
                      dataKey="value"
                      stroke="#0f766e"
                      strokeWidth={3}
                      connectNulls={false}
                      dot={renderDot}
                      isAnimationActive={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}

          {/* Statistical Outlier Box (Non-diagnostic) */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-start gap-3">
              <Info className="mt-0.5 h-5 w-5 shrink-0 text-brand-700" aria-hidden="true" />
              <div>
                <h3 className="text-base font-bold text-slate-950">
                  Statistical Comparison (Your Own History Only)
                </h3>
                <p className="mt-1 text-sm text-slate-800">{trend.ml_analysis.message}</p>
                <p className="mt-1 text-xs text-slate-600">{trend.ml_analysis.note}</p>
              </div>
            </div>
          </section>

          {/* Data table */}
          <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
            <h3 className="text-base font-bold text-slate-950">Confirmed History Points</h3>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-600">
                    <th className="py-2 pr-4">Date</th>
                    <th className="py-2 pr-4">Value</th>
                    <th className="py-2 pr-4">Printed Unit</th>
                    <th className="py-2 pr-4">Report Ref. Range</th>
                    <th className="py-2 pr-4">Statistical Note</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {trend.points.map((p, idx) => (
                    <tr key={`${p.upload_id}-${idx}`}>
                      <td className="py-2.5 pr-4 text-slate-800">{p.date}</td>
                      <td className="py-2.5 pr-4 font-mono font-semibold text-slate-950">
                        {p.is_missing ? (
                          <span className="italic text-slate-500">Absent in report (gap)</span>
                        ) : p.unit_mismatch ? (
                          <span className="text-amber-800">{p.raw_value} (UNIT_MISMATCH)</span>
                        ) : (
                          `${p.value} ${p.unit || ''}`
                        )}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-700">{p.printed_unit || '—'}</td>
                      <td className="py-2.5 pr-4 text-slate-700">
                        {p.reference_text || (p.is_missing ? '—' : 'Reference range not provided on this report')}
                      </td>
                      <td className="py-2.5 pr-4 text-xs">
                        {p.is_outlier ? (
                          <span className="rounded-full bg-amber-100 px-2.5 py-1 font-semibold text-amber-900">
                            {p.outlier_label} (Rank #{p.outlier_rank})
                          </span>
                        ) : p.is_missing ? (
                          <span className="text-slate-400">Not interpolated</span>
                        ) : (
                          <span className="text-slate-600">{p.outlier_label || '—'}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                  {trend.points.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-slate-600">
                        No confirmed reports contain this test yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
};
