import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Mail, BellRing, ShieldCheck, AlertCircle, CheckCircle2 } from "lucide-react";
import axios from "axios";
import api from "../services/api";

type RecoveryMethod = "EMAIL" | "CRM_NOTIFICATION";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [methods, setMethods] = useState<RecoveryMethod[] | null>(null);
  const [method, setMethod] = useState<RecoveryMethod>("EMAIL");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const getOptions = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);
    try {
      const response = await api.post<{ methods: RecoveryMethod[] }>(
        "/auth/password-recovery-options",
        { email: email.trim() },
      );
      const available = response.data.methods;
      setMethods(available);
      setMethod("EMAIL");
    } catch (err: unknown) {
      setError(axios.isAxiosError(err)
        ? (typeof err.response?.data?.detail === "string" ? err.response.data.detail : "Unable to load recovery options. Please try again.")
        : "Unable to load recovery options. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const submitRequest = async () => {
    setError("");
    setSuccess("");
    setLoading(true);
    try {
      const response = await api.post<{ message: string }>("/auth/forgot-password", {
        email: email.trim(),
        method,
      });
      setSuccess(response.data.message || "Your request has been submitted to the administrators.");
      setMethods(null);
    } catch (err: unknown) {
      setError(axios.isAxiosError(err)
        ? (typeof err.response?.data?.detail === "string" ? err.response.data.detail : "Unable to submit the request. Please try again.")
        : "Unable to submit the request. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-10">
      <section className="w-full max-w-lg overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="bg-slate-900 px-7 py-8 text-white">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-blue-600"><ShieldCheck size={25} /></div>
          <h1 className="text-2xl font-bold">Recover your account</h1>
          <p className="mt-2 text-sm leading-6 text-slate-300">Submit a password recovery request. An IOFT CRM administrator will review and complete the reset.</p>
        </div>
        <div className="space-y-6 px-7 py-8">
          {error && <div role="alert" className="flex gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle size={18} />{error}</div>}
          {success && <div role="status" className="flex gap-2 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800"><CheckCircle2 size={18} />{success}</div>}

          {!methods && !success && (
            <form onSubmit={getOptions} className="space-y-5">
              <div>
                <label htmlFor="recovery-email" className="mb-2 block text-sm font-semibold text-slate-700">CRM account email</label>
                <input id="recovery-email" type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Enter your registered email" className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100" />
              </div>
              <button type="submit" disabled={loading} className="w-full rounded-lg bg-blue-700 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{loading ? "Checking options…" : "Continue"}</button>
            </form>
          )}

          {methods && !success && (
            <div className="space-y-4">
              <p className="text-sm text-slate-600">Select a recovery method for <strong>{email}</strong>.</p>
              {methods.includes("EMAIL") && (
                <button type="button" onClick={() => setMethod("EMAIL")} className={`flex w-full items-start gap-3 rounded-xl border p-4 text-left ${method === "EMAIL" ? "border-blue-600 bg-blue-50 ring-1 ring-blue-600" : "border-slate-200 hover:border-slate-400"}`}>
                  <Mail className="mt-0.5 text-blue-700" size={21} /><span><strong className="block text-sm text-slate-900">Administrator email</strong><span className="mt-1 block text-xs leading-5 text-slate-500">Send the request to the configured active CRM administrators by email.</span></span>
                </button>
              )}
              {methods.includes("CRM_NOTIFICATION") && (
                <button type="button" onClick={() => setMethod("CRM_NOTIFICATION")} className={`flex w-full items-start gap-3 rounded-xl border p-4 text-left ${method === "CRM_NOTIFICATION" ? "border-blue-600 bg-blue-50 ring-1 ring-blue-600" : "border-slate-200 hover:border-slate-400"}`}>
                  <BellRing className="mt-0.5 text-blue-700" size={21} /><span><strong className="block text-sm text-slate-900">CRM notification</strong><span className="mt-1 block text-xs leading-5 text-slate-500">Send a request to the administrators' CRM notification inbox.</span></span>
                </button>
              )}
              <button type="button" onClick={() => void submitRequest()} disabled={loading} className="w-full rounded-lg bg-blue-700 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{loading ? "Submitting request…" : "Submit recovery request"}</button>
              <button type="button" onClick={() => { setMethods(null); setError(""); }} className="w-full text-sm font-medium text-slate-500 hover:text-slate-800">Use a different email</button>
            </div>
          )}
          {success && <button type="button" onClick={() => { setSuccess(""); setEmail(""); }} className="w-full rounded-lg bg-blue-700 px-4 py-3 text-sm font-semibold text-white">Submit another request</button>}
          <Link to="/login" className="flex items-center justify-center gap-2 text-sm font-medium text-slate-600 hover:text-blue-700"><ArrowLeft size={16} />Back to login</Link>
        </div>
      </section>
    </main>
  );
}
