import React from 'react';

const STYLE_MAP: Record<string, string> = {
  OK: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  VERIFIED: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  WITHIN_REPORT_RANGE: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  NEEDS_REVIEW: 'bg-amber-100 text-amber-900 border-amber-300',
  NEEDS_VERIFICATION: 'bg-amber-100 text-amber-900 border-amber-300',
  BELOW_REPORT_RANGE: 'bg-sky-100 text-sky-900 border-sky-300',
  ABOVE_REPORT_RANGE: 'bg-orange-100 text-orange-900 border-orange-300',
  OUTSIDE_REPORT_RANGE: 'bg-orange-100 text-orange-900 border-orange-300',
  NO_RANGE_PROVIDED: 'bg-slate-100 text-slate-800 border-slate-300',
  MISSING: 'bg-rose-100 text-rose-900 border-rose-300',
  MISSING_VALUE: 'bg-rose-100 text-rose-900 border-rose-300',
  FAILED: 'bg-rose-100 text-rose-900 border-rose-300',
  PROCESSING: 'bg-indigo-100 text-indigo-900 border-indigo-300',
  PASSWORD_REQUIRED: 'bg-amber-100 text-amber-900 border-amber-300',
};

const LABEL_MAP: Record<string, string> = {
  OK: 'OK',
  NEEDS_REVIEW: 'Needs Review',
  MISSING: 'Missing',
  NEEDS_VERIFICATION: 'Needs Verification',
  VERIFIED: 'Verified',
  WITHIN_REPORT_RANGE: 'Within Report Range',
  BELOW_REPORT_RANGE: 'Below Report Range',
  ABOVE_REPORT_RANGE: 'Above Report Range',
  NO_RANGE_PROVIDED: 'No Range Printed',
  MISSING_VALUE: 'Value Missing',
  FAILED: 'Failed',
  PROCESSING: 'Processing',
  PASSWORD_REQUIRED: 'Password Required',
};

export const StatusBadge: React.FC<{ status: string; label?: string }> = ({ status, label }) => {
  const cls = STYLE_MAP[status] || 'bg-slate-100 text-slate-800 border-slate-300';
  const text = label || LABEL_MAP[status] || status.replace(/_/g, ' ');
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${cls}`}
    >
      {text}
    </span>
  );
};
