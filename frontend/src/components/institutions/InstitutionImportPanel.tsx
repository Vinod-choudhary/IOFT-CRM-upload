import { useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  Upload,
  X,
} from "lucide-react";
import api from "../../services/api";

type ImportType = "institutions" | "contacts";

interface ImportPreviewRow {
  institution_id?: number;
  institution_name?: string;
  name?: string;
  institution_type?: string;
  city?: string | null;
  full_name?: string;
  email?: string | null;
}

interface ImportRowError {
  row_number: number;
  error: string | Array<{ msg?: string }>;
}

interface ImportPreviewResponse {
  import_type: ImportType;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  can_confirm: boolean;
  preview: ImportPreviewRow[];
  errors: ImportRowError[];
  message: string;
}

interface ImportResult {
  message?: string;
  import_type?: ImportType;
  created_count?: number;
  created_ids?: number[];
}

interface InstitutionImportPanelProps {
  onClose: () => void;
  onImported: () => void;
}

const TEMPLATES: Record<ImportType, string> = {
  institutions: "name,institution_type,state,district,city,official_name,website,official_email,phone,alternate_phone,country,locality,pincode,address,source,assigned_employee_id,notes\nExample School,SCHOOL,Maharashtra,Mumbai Suburban,Mumbai,,,,,,India,,,,,,",
  contacts: "institution_id,full_name,designation,department,email,phone,alternate_phone,is_primary,preferred_communication,decision_making_authority,contact_status,notes\n1,Example Contact,Principal,Administration,contact@example.com,9876543210,,true,EMAIL,false,ACTIVE,",
};

function downloadTemplate(type: ImportType) {
  const blob = new Blob([TEMPLATES[type]], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${type}-import-template.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

function getImportErrorMessage(error: unknown, fallback: string): string {
  const response = (error as { response?: { data?: { detail?: unknown } } })?.response;
  const detail = response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    const message = (detail as { message?: unknown }).message;
    const rowErrors = (detail as { errors?: ImportRowError[] }).errors;
    if (typeof message === "string") {
      if (Array.isArray(rowErrors) && rowErrors.length) {
        return `${message} ${rowErrors.map((item) => `Row ${item.row_number}: ${formatRowError(item.error)}`).join("; ")}`;
      }
      return message;
    }
  }
  return fallback;
}

function formatRowError(error: ImportRowError["error"]): string {
  if (typeof error === "string") return error;
  return error.map((item) => item.msg).filter(Boolean).join(", ") || "Invalid row.";
}

export default function InstitutionImportPanel({
  onClose,
  onImported,
}: InstitutionImportPanelProps) {
  const [importType, setImportType] = useState<ImportType>("institutions");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [confirmLoading, setConfirmLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  const previewRows = useMemo(() => preview?.preview ?? [], [preview]);

  const chooseType = (value: ImportType) => {
    setImportType(value);
    setFile(null);
    setPreview(null);
    setError("");
    setSuccess("");
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const chooseFile = (selected: File | null) => {
    setFile(selected);
    setPreview(null);
    setError("");
    setSuccess("");
  };

  const buildFormData = () => {
    if (!file) throw new Error("Choose a CSV file first.");
    const form = new FormData();
    form.append("import_type", importType);
    form.append("file", file);
    return form;
  };

  const runPreview = async () => {
    if (!file) {
      setError("Choose a CSV or XLSX file before previewing.");
      return;
    }
    setPreviewLoading(true);
    setError("");
    setSuccess("");
    try {
      const response = await api.post<ImportPreviewResponse>(
        "/institutions/import/preview",
        buildFormData(),
      );
      setPreview(response.data);
    } catch (err: unknown) {
      setPreview(null);
      setError(getImportErrorMessage(err, "Unable to preview this spreadsheet."));
    } finally {
      setPreviewLoading(false);
    }
  };

  const confirmImport = async () => {
    if (!file || !preview?.can_confirm) return;
    const approved = window.confirm(
      `Import ${preview.valid_rows} ${importType} record(s)? This action will create records and cannot be automatically undone.`,
    );
    if (!approved) return;

    setConfirmLoading(true);
    setError("");
    setSuccess("");
    try {
      const response = await api.post<ImportResult>(
        "/institutions/import/confirm",
        buildFormData(),
      );
      const count = response.data.created_count ?? preview.valid_rows;
      setSuccess(response.data.message ?? `Successfully imported ${count} record(s).`);
      setPreview(null);
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      onImported();
    } catch (err: unknown) {
      setError(getImportErrorMessage(err, "Import failed. No records were imported."));
    } finally {
      setConfirmLoading(false);
    }
  };

  return (
    <section className="rounded-2xl border border-blue-200 bg-white p-5 shadow-sm" aria-labelledby="institution-import-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="text-blue-600" size={20} />
            <h2 id="institution-import-title" className="text-lg font-semibold text-slate-900">Import institutions and contacts</h2>
          </div>
          <p className="mt-1 text-sm text-slate-500">Upload a CSV or Excel workbook, validate every row, review the preview, then confirm the import.</p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close import panel" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
          <X size={18} />
        </button>
      </div>

      <div className="mt-5 grid gap-4 md:grid-cols-2">
        <label className="block text-sm font-medium text-slate-700">
          Import type
          <select
            value={importType}
            onChange={(event) => chooseType(event.target.value as ImportType)}
            className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
          >
            <option value="institutions">Institutions</option>
            <option value="contacts">Institution contacts</option>
          </select>
        </label>
        <div className="flex items-end">
          <button type="button" onClick={() => downloadTemplate(importType)} className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50">
            Download {importType === "institutions" ? "institution" : "contact"} CSV template
          </button>
        </div>
      </div>

      <div className="mt-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
        <label htmlFor="institution-import-file" className="block text-sm font-medium text-slate-700">CSV file (maximum 5 MB and 1,000 data rows)</label>
        <input
          ref={fileInputRef}
          id="institution-import-file"
          type="file"
          accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
          className="mt-2 block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-100 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-blue-700 hover:file:bg-blue-200"
        />
        {file && <p className="mt-2 break-all text-xs text-slate-500">Selected: {file.name} ({Math.ceil(file.size / 1024)} KB)</p>}
        <p className="mt-2 text-xs text-slate-500">UTF-8 CSV only. Preview does not create or modify records. Confirmation revalidates the uploaded file.</p>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" onClick={() => void runPreview()} disabled={!file || previewLoading || confirmLoading} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50">
          {previewLoading ? <Loader2 size={16} className="animate-spin" /> : <Upload size={16} />}
          {previewLoading ? "Validating…" : "Preview import"}
        </button>
        <button type="button" onClick={() => { chooseFile(null); }} disabled={previewLoading || confirmLoading} className="rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50">Clear file</button>
      </div>

      {error && <div role="alert" className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle size={17} className="mt-0.5 shrink-0" /><span>{error}</span></div>}
      {success && <div role="status" className="mt-4 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700"><CheckCircle2 size={17} className="mt-0.5 shrink-0" /><span>{success}</span></div>}

      {preview && (
        <div className="mt-5 space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              ["Total rows", preview.total_rows],
              ["Valid rows", preview.valid_rows],
              ["Invalid rows", preview.invalid_rows],
              ["Ready to import", preview.can_confirm ? "Yes" : "No"],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <p className="text-xs text-slate-500">{label}</p>
                <p className="mt-1 text-lg font-semibold text-slate-900">{value}</p>
              </div>
            ))}
          </div>

          {previewRows.length > 0 && (
            <div className="overflow-hidden rounded-xl border border-slate-200">
              <div className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold text-slate-700">Valid record preview (first {previewRows.length})</div>
              <div className="max-h-64 overflow-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                  <thead className="sticky top-0 bg-white text-xs uppercase text-slate-500"><tr>
                    {importType === "institutions" ? <><th className="px-4 py-2">Institution</th><th className="px-4 py-2">Type</th><th className="px-4 py-2">City</th></> : <><th className="px-4 py-2">Institution ID</th><th className="px-4 py-2">Institution</th><th className="px-4 py-2">Contact</th><th className="px-4 py-2">Email</th></>}
                  </tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {previewRows.map((row, index) => <tr key={`${row.institution_id ?? "institution"}-${index}`}>
                      {importType === "institutions" ? <><td className="px-4 py-2 font-medium text-slate-800">{row.name}</td><td className="px-4 py-2">{row.institution_type}</td><td className="px-4 py-2">{row.city || "—"}</td></> : <><td className="px-4 py-2">{row.institution_id}</td><td className="px-4 py-2">{row.institution_name}</td><td className="px-4 py-2 font-medium text-slate-800">{row.full_name}</td><td className="px-4 py-2">{row.email || "—"}</td></>}
                    </tr>)}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {preview.errors.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-amber-900"><AlertCircle size={17} /> Correct these rows and preview again</div>
              <ul className="mt-2 max-h-48 list-disc space-y-1 overflow-auto pl-5 text-sm text-amber-800">
                {preview.errors.map((item) => <li key={item.row_number}>Row {item.row_number}: {formatRowError(item.error)}</li>)}
              </ul>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
            <p className="text-xs text-slate-500">{preview.message}</p>
            <button type="button" onClick={() => void confirmImport()} disabled={!preview.can_confirm || confirmLoading || previewLoading} className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50">
              {confirmLoading ? <Loader2 size={16} className="animate-spin" /> : <CheckCircle2 size={16} />}
              {confirmLoading ? "Importing…" : `Confirm ${preview.valid_rows} record(s)`}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
