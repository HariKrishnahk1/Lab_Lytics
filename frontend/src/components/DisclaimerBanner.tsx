import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { MEDICAL_DISCLAIMER } from '../types';

export const DisclaimerBanner: React.FC<{ compact?: boolean; text?: string }> = ({
  compact = false,
  text = MEDICAL_DISCLAIMER,
}) => (
  <aside
    role="note"
    aria-label="Medical safety disclaimer"
    className={`rounded-xl border border-amber-400 bg-amber-50 text-amber-950 ${
      compact ? 'px-4 py-2.5 text-sm' : 'px-5 py-4 text-sm sm:text-base'
    }`}
  >
    <div className="flex items-start gap-3">
      <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
      <p className="leading-relaxed">
        <strong className="font-semibold">Not a diagnostic tool:</strong> {text}
      </p>
    </div>
  </aside>
);
