import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Download, History, Loader2, Upload, X } from "lucide-react";
import api from "../../services/api";
import { getApiErrorMessage } from "../../services/apiError";

interface DocumentVersion {
  id: number;
  document_id: number;
  version_number: number;
  original_filename: string;
  file_size: number;
  mime_type: string;
  change_description: string | null;
  uploaded_by_id: number;
  uploaded_at: string;
}

interface Props {
  documentId: number;
  documentName: string;
  onClose: () => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function DocumentVersionHistory({ documentId, documentName, onClose }: Props) {
  const [versions, setVersions] = useState<DocumentVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get<DocumentVersion[]>(`/documents/${documentId}/versions`);
      setVersions(response.data);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load document version history."));
    } finally {
      setLoading(false);
    }
  }, [documentId]);

  useEffect(() => { void load(); }, [load]);

  const uploadVersion = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setNotice("");
    if (!file) {
      setError("Select the replacement file first.");
      return;
    }
    const payload = new FormData();
    payload.append("file", file);
    if (description.trim()) payload.append("change_description", description.trim());
    setBusy(true);
    try {
      await api.post(`/documents/${documentId}/versions`, payload, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setFile(null);
      setDescription("");
      const input = event.currentTarget.querySelector<HTMLInputElement>('input[type="file"]');
      if (input) input.value = "";
      setNotice("New version uploaded. Previous versions remain available.");
      await load();
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to upload a new document version."));
    } finally {
      setBusy(false);
    }
  };

  const downloadVersion = async (version: DocumentVersion) => {
    setBusy(true);
    setError("");
    try {
      const response = await api.get<Blob>(`/documents/${documentId}/versions/${version.id}/download`, { responseType: "blob" });
      const url = URL.createObjectURL(response.data);
      const anchor = window.document.createElement("a");
      anchor.href = url;
      anchor.download = version.original_filename;
      window.document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to download this version."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[120] flex items-center justify-center overflow-y-auto bg-slate-950/50 p-4" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !busy) onClose(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="document-version-title" className="my-auto w-full max-w-2xl overflow-hidden rounded-2xl bg-white shadow-2xl">
        <header className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div className="flex items-center gap-3"><span className="rounded-xl bg-blue-50 p-2 text-blue-700"><History size={19} /></span><div><h2 id="document-version-title" className="font-bold text-slate-900">Version history</h2><p className="mt-0.5 max-w-md truncate text-xs text-slate-500">{documentName}</p></div></div>
          <button type="button" onClick={onClose} disabled={busy} aria-label="Close version history" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 disabled:opacity-50"><X size={18} /></button>
        </header>
        <div className="space-y-4 p-5">
          {error && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
          {notice && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{notice}</p>}
          <form onSubmit={uploadVersion} className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div><h3 className="text-sm font-semibold text-slate-800">Upload a new version</h3><p className="mt-0.5 text-xs text-slate-500">The current file will be replaced while its previous version is retained in history.</p></div>
            <input aria-label="Replacement document file" required type="file" onChange={(event) => setFile(event.target.files?.[0] ?? null)} className="block w-full text-sm text-slate-600" />
            <input aria-label="Version change description" maxLength={4000} value={description} onChange={(event) => setDescription(event.target.value)} placeholder="What changed in this version? (optional)" className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm" />
            <button type="submit" disabled={busy || !file} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{busy ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}Upload new version</button>
          </form>
          <div><div className="mb-2 flex items-center justify-between"><h3 className="text-sm font-semibold text-slate-800">Previous versions</h3><button type="button" onClick={() => void load()} disabled={loading || busy} className="text-xs font-medium text-blue-700 disabled:opacity-50">Refresh</button></div>
            {loading ? <div className="flex items-center gap-2 py-8 text-sm text-slate-500"><Loader2 size={16} className="animate-spin" />Loading history…</div> : versions.length === 0 ? <p className="rounded-lg border border-dashed border-slate-200 px-3 py-6 text-center text-sm text-slate-500">No version history is available for this document yet.</p> : <div className="max-h-64 space-y-2 overflow-y-auto">{versions.map((version) => <article key={version.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-100 p-3"><div className="min-w-0"><p className="text-sm font-semibold text-slate-800">Version {version.version_number}</p><p className="mt-0.5 truncate text-xs text-slate-600" title={version.original_filename}>{version.original_filename}</p><p className="mt-1 text-xs text-slate-400">{formatSize(version.file_size)} · {new Date(version.uploaded_at).toLocaleString()} · User #{version.uploaded_by_id}</p>{version.change_description && <p className="mt-1 text-xs text-slate-500">{version.change_description}</p>}</div><button type="button" disabled={busy} onClick={() => void downloadVersion(version)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"><Download size={14} />Download</button></article>)}</div>}
          </div>
          <p className="text-xs text-slate-400">Version history is immutable. Restoring a previous version is not available in the current backend API; download it and upload it as a new version if it needs to become current.</p>
        </div>
      </section>
    </div>
  );
}
