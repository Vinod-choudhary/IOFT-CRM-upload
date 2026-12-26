import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ShieldCheck, Clock3, CheckCircle2, AlertCircle, Eye, EyeOff } from "lucide-react";
import axios from "axios";
import api from "../services/api";

interface ResetRequest {
  id: number; user_id: number; full_name: string; email: string; role: string;
  method: string; status: string; requested_at: string; expires_at: string;
}

function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
  }
  return "Unable to complete this action. Please try again.";
}

export default function AdminPasswordResetRequests() {
  const { requestId } = useParams<{ requestId?: string }>();
  const navigate = useNavigate();
  const [requests, setRequests] = useState<ResetRequest[]>([]);
  const [selected, setSelected] = useState<ResetRequest | null>(null);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadRequests = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await api.get<{ requests: ResetRequest[] }>("/auth/password-reset-requests");
      setRequests(response.data.requests);
      if (requestId) {
        const detail = await api.get<ResetRequest>(`/auth/password-reset-requests/${requestId}`);
        setSelected(detail.data);
      } else setSelected(null);
    } catch (err) { setError(errorMessage(err)); }
    finally { setLoading(false); }
  }, [requestId]);

  useEffect(() => { void loadRequests(); }, [loadRequests]);

  const submitReset = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError(""); setSuccess("");
    if (newPassword.length < 8) { setError("Password must contain at least 8 characters."); return; }
    if (new TextEncoder().encode(newPassword).length > 72) { setError("Password must not exceed 72 UTF-8 bytes."); return; }
    if (newPassword !== confirmPassword) { setError("Password confirmation does not match."); return; }
    if (!selected) return;
    setSaving(true);
    try {
      const response = await api.post(`/auth/password-reset-requests/${selected.id}/reset`, {
        new_password: newPassword, confirm_new_password: confirmPassword,
      });
      setSuccess(response.data.message || "Password reset completed.");
      setNewPassword(""); setConfirmPassword("");
      setSelected(null);
      navigate("/admin/password-reset-requests", { replace: true });
    } catch (err) { setError(errorMessage(err)); }
    finally { setSaving(false); }
  };

  const formatDate = (value: string) => new Date(value).toLocaleString();

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-4 sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><div className="mb-2 flex items-center gap-2 text-blue-700"><ShieldCheck size={20} /><span className="text-xs font-bold uppercase tracking-wider">Administrator security</span></div><h1 className="text-2xl font-bold text-slate-900">Password reset requests</h1><p className="mt-1 text-sm text-slate-500">Review recovery requests and reset the selected user's password.</p></div>
        <Link to="/dashboard" className="flex items-center gap-2 text-sm font-medium text-slate-600 hover:text-blue-700"><ArrowLeft size={17} />Dashboard</Link>
      </div>
      {error && <div role="alert" className="flex gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle size={18} />{error}</div>}
      {success && <div role="status" className="flex gap-2 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800"><CheckCircle2 size={18} />{success}</div>}
      {loading ? <div className="rounded-xl border bg-white p-8 text-center text-sm text-slate-500">Loading requests…</div> : selected ? (
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="border-b border-slate-100 pb-5"><p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Request #{selected.id}</p><h2 className="mt-1 text-xl font-bold text-slate-900">{selected.full_name}</h2><p className="mt-1 text-sm text-slate-600">{selected.email} · {selected.role.replaceAll("_", " ")}</p><div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-500"><span>Channel: {selected.method.replaceAll("_", " ")}</span><span>Requested: {formatDate(selected.requested_at)}</span><span className="flex items-center gap-1"><Clock3 size={13} />Expires: {formatDate(selected.expires_at)}</span></div></div>
          <form onSubmit={submitReset} className="mt-6 max-w-xl space-y-4"><div><label className="mb-2 block text-sm font-semibold text-slate-700">New password</label><div className="relative"><input type={showPassword ? "text" : "password"} value={newPassword} onChange={e => setNewPassword(e.target.value)} minLength={8} maxLength={72} autoComplete="new-password" required className="w-full rounded-lg border border-slate-300 px-4 py-3 pr-12 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100" /><button type="button" onClick={() => setShowPassword(v => !v)} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500" aria-label="Toggle password visibility">{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></div><div><label className="mb-2 block text-sm font-semibold text-slate-700">Confirm new password</label><input type="password" value={confirmPassword} onChange={e => setConfirmPassword(e.target.value)} minLength={8} maxLength={72} autoComplete="new-password" required className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100" /></div><div className="rounded-lg bg-amber-50 p-3 text-xs leading-5 text-amber-800">This action changes the selected user's password and invalidates their existing login sessions. The user will need to sign in again.</div><div className="flex flex-wrap gap-3"><button type="submit" disabled={saving || Boolean(success)} className="rounded-lg bg-blue-700 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{saving ? "Resetting…" : "Reset user password"}</button><Link to="/admin/password-reset-requests" className="rounded-lg border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Back to requests</Link></div></form>
        </section>
      ) : (
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"><div className="border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">Pending requests</h2><p className="mt-1 text-xs text-slate-500">{requests.length} request(s) awaiting administrator action</p></div>{requests.length === 0 ? <p className="p-8 text-center text-sm text-slate-500">There are no pending password reset requests.</p> : <div className="divide-y divide-slate-100">{requests.map(item => <Link key={item.id} to={`/admin/password-reset-requests/${item.id}`} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 hover:bg-slate-50"><div><p className="font-semibold text-slate-900">{item.full_name}</p><p className="mt-1 text-sm text-slate-500">{item.email} · {item.role.replaceAll("_", " ")}</p><p className="mt-1 text-xs text-slate-400">{item.method.replaceAll("_", " ")} · {formatDate(item.requested_at)}</p></div><span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700">Pending · #{item.id}</span></Link>)}</div>}</section>
      )}
    </div>
  );
}
