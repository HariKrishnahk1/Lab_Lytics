import React, { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileUp, Lock, ShieldCheck } from 'lucide-react';
import { ApiError, apiFetch } from '../api/client';
import type { ReportSummary } from '../types';

const ALLOWED_EXTS = ['pdf', 'png', 'jpg', 'jpeg'];
const MAX_SIZE_BYTES = 10 * 1024 * 1024;

export const UploadReportPage: React.FC = () => {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [reportDate, setReportDate] = useState('');
  const [pdfPassword, setPdfPassword] = useState('');
  const [passwordRequired, setPasswordRequired] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [progress, setProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const validateClientFile = (file: File): string | null => {
    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!ALLOWED_EXTS.includes(ext)) {
      return 'Only PDF, PNG, JPG, and JPEG lab report files are allowed.';
    }
    if (file.size === 0) {
      return 'This file appears to be empty.';
    }
    if (file.size > MAX_SIZE_BYTES) {
      return 'This file is larger than 10 MB. Please upload a smaller copy.';
    }
    return null;
  };

  const handleFileChosen = (file: File | undefined) => {
    setError(null);
    setPasswordRequired(false);
    setPdfPassword('');
    if (!file) return;
    const msg = validateClientFile(file);
    if (msg) {
      setSelectedFile(null);
      setError(msg);
      return;
    }
    setSelectedFile(file);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Please choose a lab report file first.');
      return;
    }
    setError(null);
    setUploading(true);
    setProgress(25);

    const formData = new FormData();
    formData.append('file', selectedFile);
    if (reportDate) formData.append('report_date', reportDate);
    if (pdfPassword) formData.append('pdf_password', pdfPassword);

    try {
      const timer = setInterval(() => {
        setProgress((p) => (p < 85 ? p + 12 : p));
      }, 220);

      const res = await apiFetch<{ report: ReportSummary }>('/reports', {
        method: 'POST',
        body: formData,
      });
      clearInterval(timer);
      setProgress(100);
      setPdfPassword(''); // clear from memory immediately
      navigate(`/reports/${res.report.id}/verify`);
    } catch (err) {
      setProgress(0);
      if (err instanceof ApiError && err.code === 'PASSWORD_REQUIRED') {
        setPasswordRequired(true);
        setError(err.message);
      } else if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError('Upload failed. Please check your connection and try again.');
      }
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-950 sm:text-3xl">Upload Lab Report</h1>
        <p className="mt-1 text-base text-slate-700">
          Accepted formats: <strong>PDF, PNG, JPG, JPEG</strong> (max 10 MB, up to 10 pages). Every file is checked and encrypted before storage.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200 sm:p-8">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            handleFileChosen(e.dataTransfer.files?.[0]);
          }}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition ${
            dragActive ? 'border-brand-600 bg-brand-50' : 'border-slate-300 bg-slate-50 hover:border-brand-500'
          }`}
        >
          <FileUp className="h-12 w-12 text-brand-700" aria-hidden="true" />
          <p className="mt-3 text-base font-semibold text-slate-900">
            Drag and drop your lab report here
          </p>
          <p className="mt-1 text-sm text-slate-600">or click the button below to browse your device</p>
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
            className="sr-only"
            id="report-file-input"
            onChange={(e) => handleFileChosen(e.target.files?.[0])}
          />
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            className="mt-4 rounded-xl bg-white px-4 py-2 text-sm font-semibold text-brand-800 shadow-sm ring-1 ring-slate-300 hover:bg-slate-50"
          >
            Choose File
          </button>
          {selectedFile && (
            <p className="mt-4 rounded-lg bg-emerald-50 px-3 py-1.5 text-sm font-medium text-emerald-900 ring-1 ring-emerald-200">
              Selected: {selectedFile.name} ({(selectedFile.size / 1024).toFixed(1)} KB)
            </p>
          )}
        </div>

        <div>
          <label htmlFor="report-date" className="block text-sm font-semibold text-slate-800">
            Report Date (optional — we also look for it on the page)
          </label>
          <input
            id="report-date"
            type="date"
            value={reportDate}
            onChange={(e) => setReportDate(e.target.value)}
            className="mt-1.5 w-full max-w-xs rounded-xl border border-slate-300 px-3.5 py-2.5 text-base"
          />
        </div>

        {passwordRequired && (
          <div className="rounded-xl border border-amber-400 bg-amber-50 p-4">
            <div className="flex items-start gap-2.5">
              <Lock className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
              <div className="w-full space-y-2">
                <p className="text-sm font-semibold text-amber-950">
                  This PDF is password-protected
                </p>
                <p className="text-sm text-amber-900">
                  Enter the password once to unlock and read it. <strong>Your password is never stored.</strong>
                </p>
                <label htmlFor="pdf-password" className="sr-only">
                  PDF password
                </label>
                <input
                  id="pdf-password"
                  type="password"
                  value={pdfPassword}
                  onChange={(e) => setPdfPassword(e.target.value)}
                  placeholder="Enter PDF password for this upload"
                  className="w-full rounded-lg border border-amber-400 bg-white px-3 py-2 text-base"
                />
              </div>
            </div>
          </div>
        )}

        {error && (
          <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-900">
            {error}
          </div>
        )}

        {uploading && (
          <div aria-live="polite" className="space-y-1.5">
            <div className="flex justify-between text-xs font-semibold text-slate-700">
              <span>Uploading, checking, and reading report...</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
              <div
                className="h-full rounded-full bg-brand-700 transition-all duration-200"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-slate-100 pt-4">
          <p className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600">
            <ShieldCheck className="h-4 w-4 text-emerald-700" aria-hidden="true" />
            Encrypted at rest. Next step: review &amp; verify every extracted row.
          </p>
          <button
            type="submit"
            disabled={uploading || !selectedFile}
            className="rounded-xl bg-brand-700 px-6 py-3 text-base font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
          >
            {uploading ? 'Processing...' : passwordRequired ? 'Unlock & Read Report' : 'Upload & Extract Values'}
          </button>
        </div>
      </form>
    </div>
  );
};
