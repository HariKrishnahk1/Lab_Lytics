import React from 'react';
import { Link } from 'react-router-dom';
import { Activity, CheckCircle2, LineChart, Lock, UploadCloud } from 'lucide-react';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import { useI18n } from '../context/I18nContext';

export const LandingPage: React.FC = () => {
  const { t, lang, setLang } = useI18n();
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-2 text-xl font-extrabold text-brand-800">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 text-white">
              <Activity className="h-5 w-5" aria-hidden="true" />
            </span>
            <span>{t.appName}</span>
          </div>
          <div className="flex items-center gap-3">
            <select
              value={lang}
              onChange={(e) => setLang(e.target.value as 'en' | 'ta')}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm font-medium"
              aria-label="Select interface language"
            >
              <option value="en">English</option>
              <option value="ta">தமிழ்</option>
            </select>
            <Link
              to="/login"
              className="rounded-lg px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100"
            >
              {t.nav.signIn}
            </Link>
            <Link
              to="/register"
              className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800"
            >
              {t.nav.register}
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-12 px-4 py-12 sm:px-6">
        <DisclaimerBanner />

        <section className="rounded-3xl bg-white p-8 shadow-sm ring-1 ring-slate-200 sm:p-12">
          <p className="inline-block rounded-full bg-brand-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-brand-800 ring-1 ring-brand-200">
            Personal Lab Report Reader &amp; Tracker
          </p>
          <h1 className="mt-4 max-w-3xl text-3xl font-extrabold leading-tight tracking-tight text-slate-950 sm:text-5xl">
            {t.landing.heroTitle}
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-slate-700">
            {t.landing.heroSubtitle}
          </p>
          <div className="mt-8 flex flex-wrap gap-4">
            <Link
              to="/register"
              className="rounded-xl bg-brand-700 px-6 py-3 text-base font-semibold text-white shadow-sm hover:bg-brand-800"
            >
              {t.landing.ctaStart}
            </Link>
            <Link
              to="/login"
              className="rounded-xl border border-slate-300 bg-white px-6 py-3 text-base font-semibold text-slate-900 hover:bg-slate-100"
            >
              {t.landing.ctaSignIn}
            </Link>
          </div>
        </section>

        <section aria-label="Key capabilities" className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
          {[
            {
              icon: UploadCloud,
              title: 'Safe Upload & Reading',
              body: 'Upload PDF, PNG, or JPG reports (CBC, KFT, LFT, Lipid Profile, or custom). Password-protected PDFs are unlocked in memory once — passwords are never stored.',
            },
            {
              icon: CheckCircle2,
              title: 'You Verify Every Value',
              body: 'Review the original report page side by side with the extracted table. Edit, add, or remove rows before anything is saved as confirmed.',
            },
            {
              icon: LineChart,
              title: 'Trends With Your Ranges',
              body: 'Track changes across two or more confirmed reports using only the reference ranges printed on each report. Missing points stay visible gaps.',
            },
            {
              icon: Lock,
              title: 'Encrypted & Private',
              body: 'Files and extracted values are encrypted at rest. You control your history and can export (CSV/PDF) or permanently delete any report anytime.',
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                  <Icon className="h-6 w-6" aria-hidden="true" />
                </span>
                <h2 className="mt-4 text-lg font-bold text-slate-950">{item.title}</h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-700">{item.body}</p>
              </div>
            );
          })}
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white py-6">
        <div className="mx-auto max-w-6xl px-4 text-center text-sm text-slate-600 sm:px-6">
          LABLYTICS — Reading &amp; Tracking Platform. Never a medical diagnostic tool.
        </div>
      </footer>
    </div>
  );
};
