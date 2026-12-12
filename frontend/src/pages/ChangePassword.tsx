import { useEffect, useState, type FormEvent } from "react";
import axios from "axios";
import { useNavigate } from "react-router-dom";
import {
  LockKeyhole, Eye, EyeOff, CheckCircle2, AlertCircle, ArrowLeft, ShieldCheck,
} from "lucide-react";

import api from "../services/api";
import { useAuth } from "../context/AuthContext";

export default function ChangePassword() {
  const navigate = useNavigate();
  const { logout } = useAuth();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState({
    current: false, new: false, confirm: false,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (!success) return;
    const redirectTimer = window.setTimeout(() => {
      navigate("/login", { replace: true });
    }, 2000);
    return () => window.clearTimeout(redirectTimer);
  }, [success, navigate]);

  const toggleVisibility = (field: keyof typeof showPasswords) => {
    setShowPasswords((previous) => ({
      ...previous, [field]: !previous[field],
    }));
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (newPassword.length < 8) {
      setError("New password must contain at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }
    if (currentPassword === newPassword) {
      setError("New password must be different from your current password.");
      return;
    }

    setLoading(true);
    try {
      const response = await api.post("/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
        confirm_new_password: confirmPassword,
      });

      // Clear both React authentication state and local storage.
      await logout();

      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setSuccess(
        response.data?.message ||
          "Your password has been changed successfully."
      );
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail;
        setError(
          typeof detail === "string"
            ? detail
            : "Unable to change password. Please try again."
        );
      } else {
        setError("An unexpected error occurred.");
      }
    } finally {
      setLoading(false);
    }
  };

  const passwordFields = [
    {
      label: "Current Password",
      value: currentPassword,
      setter: setCurrentPassword,
      field: "current" as const,
    },
    {
      label: "New Password",
      value: newPassword,
      setter: setNewPassword,
      field: "new" as const,
    },
    {
      label: "Confirm New Password",
      value: confirmPassword,
      setter: setConfirmPassword,
      field: "confirm" as const,
    },
  ];

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8 sm:px-8">
      <div className="mx-auto max-w-2xl">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="mb-6 flex items-center gap-2 text-sm font-medium text-slate-600 transition hover:text-slate-900"
        >
          <ArrowLeft size={18} />
          Back
        </button>

        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-200 px-6 py-7 sm:px-8">
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
              <LockKeyhole size={24} />
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Change Password
            </h1>
            <p className="mt-2 text-sm text-slate-500">
              Update your account password to keep your IOFT CRM account secure.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-6 px-6 py-7 sm:px-8">
            {error && (
              <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                <AlertCircle size={19} className="mt-0.5 shrink-0" />
                <span>{error}</span>
              </div>
            )}
            {success && (
              <div className="flex items-start gap-3 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700">
                <CheckCircle2 size={19} className="mt-0.5 shrink-0" />
                <span>{success} Redirecting to login...</span>
              </div>
            )}

            {passwordFields.map((item) => (
              <div key={item.field}>
                <label className="mb-2 block text-sm font-semibold text-slate-700">
                  {item.label}
                </label>
                <div className="relative">
                  <input
                    type={showPasswords[item.field] ? "text" : "password"}
                    value={item.value}
                    onChange={(event) => item.setter(event.target.value)}
                    required
                    autoComplete="off"
                    minLength={item.field === "current" ? 1 : 8}
                    maxLength={72}
                    disabled={loading || Boolean(success)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-4 py-3 pr-12 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-100"
                    placeholder={`Enter ${item.label.toLowerCase()}`}
                  />
                  <button
                    type="button"
                    onClick={() => toggleVisibility(item.field)}
                    disabled={Boolean(success)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 disabled:cursor-not-allowed"
                    aria-label={`Toggle ${item.label} visibility`}
                  >
                    {showPasswords[item.field] ? (
                      <EyeOff size={19} />
                    ) : (
                      <Eye size={19} />
                    )}
                  </button>
                </div>
              </div>
            ))}

            <div className="rounded-lg border border-blue-100 bg-blue-50 p-4">
              <div className="flex items-start gap-3">
                <ShieldCheck size={20} className="mt-0.5 shrink-0 text-blue-700" />
                <div>
                  <p className="text-sm font-semibold text-blue-900">
                    Password security
                  </p>
                  <p className="mt-1 text-xs leading-5 text-blue-800">
                    Use at least 8 characters. After changing your password,
                    your existing login sessions will be invalidated and you
                    will need to log in again.
                  </p>
                </div>
              </div>
            </div>

            <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-end">
              <button
                type="button"
                onClick={() => navigate(-1)}
                disabled={loading}
                className="rounded-lg border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={loading || Boolean(success)}
                className="rounded-lg bg-blue-700 px-6 py-3 text-sm font-semibold text-white transition hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? "Updating Password..." : "Update Password"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
