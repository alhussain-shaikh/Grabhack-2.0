import { FileUp, Loader2 } from 'lucide-react';
import { useState } from 'react';
import { api } from '../lib/api';
import type { Candidate } from '../types/api';

interface Props {
  onUploaded: (candidate: Candidate) => void | Promise<void>;
}

const ACCEPTED_EXTENSIONS = ['.txt', '.md', '.pdf'];
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

function validateFile(file: File): string {
  const name = file.name.toLowerCase();
  const hasAllowedExtension = ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext));
  if (!hasAllowedExtension) {
    return 'Upload a .txt, .md, or .pdf resume.';
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return 'File is too large. Keep uploads below 5MB for demo stability.';
  }
  return '';
}

export function UploadPanel({ onUploaded }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [isReferral, setIsReferral] = useState(false);
  const [status, setStatus] = useState<string>('');
  const [loading, setLoading] = useState(false);

  async function upload() {
    if (!file) return;
    const validationError = validateFile(file);
    if (validationError) {
      setStatus(validationError);
      return;
    }
    setLoading(true);
    setStatus('Parsing resume with LLM...');
    try {
      const candidate = await api.uploadCandidate(file, isReferral);
      await onUploaded(candidate);
      setFile(null);
      setIsReferral(false);
      setStatus('Resume parsed and added to queue. Click "Run Analysis" for detailed scoring.');
    } catch (error) {
      setStatus(error instanceof Error ? error.message : 'Upload failed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="panel p-4">
      <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
        Resume upload
      </p>
      <label className="mt-3 flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed border-white/20 bg-white/[0.03] px-4 py-6 text-center transition hover:border-grab-green/60 hover:bg-grab-green/5">
        <FileUp className="h-6 w-6 text-grab-green" />
        <span className="mt-2 text-sm text-zinc-200">
          {file ? file.name : 'Choose .txt, .md, or .pdf resume'}
        </span>
        <span className="mt-1 text-xs text-zinc-500">LLM parses resume, then click Run Analysis for scoring.</span>
        <input
          className="hidden"
          type="file"
          accept=".txt,.md,.pdf"
          onChange={(event) => {
            const next = event.target.files?.[0] ?? null;
            setFile(next);
            setStatus(next ? validateFile(next) : '');
          }}
        />
      </label>
      <label className="mt-3 inline-flex items-center gap-2 text-xs text-zinc-300">
        <input
          type="checkbox"
          checked={isReferral}
          onChange={(event) => setIsReferral(event.target.checked)}
          className="h-4 w-4 rounded border-white/20 bg-ink-900 text-grab-green"
        />
        Mark as referral candidate
      </label>
      <button
        type="button"
        disabled={!file || loading}
        onClick={upload}
        className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-md bg-grab-green px-4 py-2.5 text-sm font-semibold text-black transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
        Parse resume
      </button>
      {status && <p className="mt-3 text-xs leading-5 text-zinc-400">{status}</p>}
    </section>
  );
}

