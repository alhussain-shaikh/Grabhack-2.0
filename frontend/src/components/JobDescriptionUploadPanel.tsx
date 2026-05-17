import { FileText, Loader2 } from 'lucide-react';
import { useState } from 'react';
import { api } from '../lib/api';
import type { Role } from '../types/api';

interface Props {
  onUploaded: (role: Role) => void;
}

const ACCEPTED_EXTENSIONS = ['.txt', '.md', '.pdf'];
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

function validateFile(file: File): string {
  const name = file.name.toLowerCase();
  const hasAllowedExtension = ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext));
  if (!hasAllowedExtension) {
    return 'Upload a .txt, .md, or .pdf job description.';
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return 'File is too large. Keep uploads below 5MB for demo stability.';
  }
  return '';
}

export function JobDescriptionUploadPanel({ onUploaded }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState('');
  const [loading, setLoading] = useState(false);

  async function upload() {
    if (!file) return;
    const validationError = validateFile(file);
    if (validationError) {
      setStatus(validationError);
      return;
    }
    setLoading(true);
    setStatus('');
    try {
      const role = await api.uploadRole(file);
      onUploaded(role);
      setFile(null);
      setStatus(`Job description parsed: ${role.title}`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : 'Job description upload failed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="panel p-4">
      <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
        Job description upload
      </p>
      <label className="mt-3 flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed border-white/20 bg-white/[0.03] px-4 py-6 text-center transition hover:border-blue-300/60 hover:bg-blue-300/5">
        <FileText className="h-6 w-6 text-blue-200" />
        <span className="mt-2 text-sm text-zinc-200">
          {file ? file.name : 'As of now only .txt job descriptions are supported'}
        </span>
        <span className="mt-1 text-xs text-zinc-500">
          Parses role level, team, experience, stack, and responsibilities.
        </span>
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
      <button
        type="button"
        disabled={!file || loading}
        onClick={upload}
        className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-md border border-blue-300/40 bg-blue-300/10 px-4 py-2.5 text-sm font-semibold text-blue-100 transition hover:bg-blue-300/20 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
        Parse job description
      </button>
      {status && <p className="mt-3 text-xs leading-5 text-zinc-400">{status}</p>}
    </section>
  );
}

