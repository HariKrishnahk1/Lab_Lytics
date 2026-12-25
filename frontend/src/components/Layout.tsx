import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Cpu,
  FileCheck2,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Menu,
  ScrollText,
  Settings,
  ShieldCheck,
  Sliders,
  Upload,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../context/I18nContext';
import { DisclaimerBanner } from './DisclaimerBanner';

export const AppLayout: React.FC<{ adminMode?: boolean }> = ({ adminMode = false }) => {
  const { user, logout } = useAuth();
  const { t, lang, setLang } = useI18n();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const userLinks: Array<{ to: string; label: string; icon: React.ComponentType<{ className?: string }>; end?: boolean }> = [
    { to: '/dashboard', label: t.nav.dashboard, icon: LayoutDashboard },
    { to: '/upload', label: t.nav.upload, icon: Upload },
    { to: '/reports', label: t.nav.reports, icon: FileCheck2 },
    { to: '/trends', label: t.nav.trends, icon: Activity },
    { to: '/settings', label: t.nav.profile, icon: Settings },
  ];

  const adminLinks: Array<{ to: string; label: string; icon: React.ComponentType<{ className?: string }>; end?: boolean }> = [
    { to: '/admin', label: 'Admin Dashboard', icon: ShieldCheck, end: true },
    { to: '/admin/users', label: 'Users', icon: Users },
    { to: '/admin/uploads', label: 'Upload Queue', icon: FileSpreadsheet },
    { to: '/admin/parsers', label: 'Parsers & Synonyms', icon: Sliders },
    { to: '/admin/models', label: 'ML Models', icon: Cpu },
    { to: '/admin/audit-logs', label: 'Audit Logs', icon: ScrollText },
    { to: '/admin/settings', label: 'System Settings', icon: Settings },
  ];

  const links = adminMode ? adminLinks : userLinks;

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMenuOpen((v) => !v)}
              className="rounded-lg p-2 text-slate-700 hover:bg-slate-100 lg:hidden"
              aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            >
              {menuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
            </button>
            <Link
              to={adminMode ? '/admin' : '/dashboard'}
              className="flex items-center gap-2 text-xl font-extrabold tracking-tight text-brand-800"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 text-white">
                <Activity className="h-5 w-5" aria-hidden="true" />
              </span>
              <span>LABLYTICS</span>
              {adminMode && (
                <span className="rounded-md bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">
                  ADMIN
                </span>
              )}
            </Link>
          </div>

          <div className="flex items-center gap-3">
            {user?.role === 'ADMIN' && (
              <Link
                to={adminMode ? '/dashboard' : '/admin'}
                className="hidden rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-semibold text-slate-800 hover:bg-slate-100 sm:inline-flex"
              >
                {adminMode ? 'User Portal' : t.nav.admin}
              </Link>
            )}
            <label className="sr-only" htmlFor="lang-select">
              Language
            </label>
            <select
              id="lang-select"
              value={lang}
              onChange={(e) => setLang(e.target.value as 'en' | 'ta')}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm font-medium text-slate-800"
              aria-label="Select interface language"
            >
              <option value="en">EN</option>
              <option value="ta">தமிழ்</option>
            </select>
            <span className="hidden text-sm font-medium text-slate-700 md:inline">
              {user?.full_name || user?.email}
            </span>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-semibold text-slate-800 hover:bg-slate-100"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">{t.nav.signOut}</span>
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl flex-col lg:flex-row">
        <nav
          aria-label={adminMode ? 'Admin navigation' : 'Main navigation'}
          className={`${
            menuOpen ? 'block' : 'hidden'
          } border-b border-slate-200 bg-white px-4 py-4 lg:block lg:min-h-[calc(100vh-65px)] lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r`}
        >
          <ul className="space-y-1.5">
            {links.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    onClick={() => setMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                        isActive
                          ? 'bg-brand-700 text-white shadow-sm'
                          : 'text-slate-700 hover:bg-slate-100 hover:text-slate-950'
                      }`
                    }
                  >
                    <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>

        <main id="main-content" className="min-w-0 flex-1 space-y-6 px-4 py-6 sm:px-6 lg:px-8">
          <DisclaimerBanner compact />
          <Outlet />
        </main>
      </div>
    </div>
  );
};
