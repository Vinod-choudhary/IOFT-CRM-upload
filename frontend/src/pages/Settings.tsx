import { useNavigate } from "react-router-dom";
import {
  LockKeyhole,
  ShieldCheck,
  ChevronRight,
  Settings as SettingsIcon,
} from "lucide-react";

export default function Settings() {
  const navigate = useNavigate();

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <div className="mb-2 flex items-center gap-2 text-blue-700">
          <SettingsIcon size={22} />
          <span className="text-sm font-semibold">Account Configuration</span>
        </div>

        <h1 className="text-2xl font-bold text-slate-900">
          Settings
        </h1>

        <p className="mt-2 text-sm text-slate-500">
          Manage your password and account security.
        </p>
      </div>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-100 px-6 py-4">
          <h2 className="font-semibold text-slate-900">
            Security Settings
          </h2>

          <p className="mt-1 text-sm text-slate-500">
            Manage your account authentication and security.
          </p>
        </div>

        <button
          type="button"
          onClick={() => navigate("/change-password")}
          className="flex w-full items-center justify-between gap-4 px-6 py-5 text-left transition hover:bg-slate-50"
        >
          <div className="flex items-center gap-4">
            <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
              <LockKeyhole size={21} />
            </div>

            <div>
              <h3 className="font-semibold text-slate-900">
                Change Password
              </h3>

              <p className="mt-1 text-sm text-slate-500">
                Update your password and invalidate existing sessions.
              </p>
            </div>
          </div>

          <ChevronRight size={20} className="shrink-0 text-slate-400" />
        </button>

        <div className="flex items-center gap-3 border-t border-slate-100 px-6 py-4">
          <ShieldCheck size={19} className="text-green-600" />

          <p className="text-xs text-slate-500">
            Your account security is managed through authenticated backend services.
          </p>
        </div>
      </section>
    </div>
  );
}