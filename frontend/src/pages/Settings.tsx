import { useEffect, useState } from "react";
import {
  Bell,
  CheckCircle2,
  ChevronRight,
  LockKeyhole,
  ShieldCheck,
  Settings as SettingsIcon,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import api from "../services/api";

type PreferenceCategory = "FOLLOW_UP" | "TRAINING" | "ASSIGNMENT" | "ACCOUNT";

interface NotificationPreference {
  category: PreferenceCategory;
  in_app_enabled: boolean;
  updated_at: string | null;
}

const CATEGORY_DETAILS: Array<{
  category: PreferenceCategory;
  title: string;
  description: string;
}> = [
  {
    category: "FOLLOW_UP",
    title: "Follow-up reminders",
    description: "Upcoming, due-today, overdue and reassigned follow-ups.",
  },
  {
    category: "TRAINING",
    title: "Training updates",
    description: "Upcoming training activities and training schedule changes.",
  },
  {
    category: "ASSIGNMENT",
    title: "Trainer assignments",
    description: "New assignments, updates and reassignment notices.",
  },
  {
    category: "ACCOUNT",
    title: "Account and trainer identity updates",
    description: "Updates related to trainer identity requests and account activity.",
  },
];

export default function Settings() {
  const navigate = useNavigate();
  const [preferences, setPreferences] = useState<NotificationPreference[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    const loadPreferences = async () => {
      setLoading(true);
      setError("");
      try {
        const response = await api.get<{ preferences: NotificationPreference[] }>(
          "/notifications/preferences"
        );
        if (active) setPreferences(response.data.preferences);
      } catch {
        if (active) setError("Unable to load notification preferences. Please refresh and try again.");
      } finally {
        if (active) setLoading(false);
      }
    };
    void loadPreferences();
    return () => { active = false; };
  }, []);

  const updateLocalPreference = (category: PreferenceCategory, enabled: boolean) => {
    setSuccess("");
    setPreferences((current) => current.map((item) =>
      item.category === category ? { ...item, in_app_enabled: enabled } : item
    ));
  };

  const savePreferences = async () => {
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const response = await api.put<{ preferences: NotificationPreference[] }>(
        "/notifications/preferences",
        {
          preferences: preferences.map(({ category, in_app_enabled }) => ({
            category,
            in_app_enabled,
          })),
        }
      );
      setPreferences(response.data.preferences);
      setSuccess("Notification preferences saved successfully.");
    } catch {
      setError("Unable to save notification preferences. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <div className="mb-2 flex items-center gap-2 text-blue-700">
          <SettingsIcon size={22} />
          <span className="text-sm font-semibold">Account Configuration</span>
        </div>
        <h1 className="text-2xl font-bold text-slate-900">Settings</h1>
        <p className="mt-2 text-sm text-slate-500">
          Manage your notification preferences and account security.
        </p>
      </div>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex items-start gap-3 border-b border-slate-100 px-6 py-4">
          <div className="mt-0.5 rounded-lg bg-blue-50 p-2 text-blue-700">
            <Bell size={20} />
          </div>
          <div>
            <h2 className="font-semibold text-slate-900">In-app notifications</h2>
            <p className="mt-1 text-sm text-slate-500">
              Choose which operational notification categories appear in your inbox.
            </p>
          </div>
        </div>

        {loading ? (
          <div className="px-6 py-8 text-sm text-slate-500">Loading preferences…</div>
        ) : (
          <div className="divide-y divide-slate-100">
            {CATEGORY_DETAILS.map((item) => {
              const preference = preferences.find((entry) => entry.category === item.category);
              const enabled = preference?.in_app_enabled ?? true;
              return (
                <div key={item.category} className="flex items-center justify-between gap-5 px-6 py-5">
                  <div>
                    <h3 className="font-medium text-slate-900">{item.title}</h3>
                    <p className="mt-1 text-sm text-slate-500">{item.description}</p>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={enabled}
                    aria-label={`${item.title} ${enabled ? "enabled" : "disabled"}`}
                    onClick={() => updateLocalPreference(item.category, !enabled)}
                    className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition ${enabled ? "bg-blue-600" : "bg-slate-300"}`}
                  >
                    <span className={`inline-block h-4 w-4 transform rounded-full bg-white transition ${enabled ? "translate-x-6" : "translate-x-1"}`} />
                  </button>
                </div>
              );
            })}
          </div>
        )}

        <div className="border-t border-slate-100 px-6 py-4">
          <p className="mb-4 text-xs text-slate-500">
            Critical system and security alerts remain enabled. These preferences affect in-app notifications only; external email or messaging channels are not configured here.
          </p>
          {error && <p role="alert" className="mb-3 text-sm text-red-600">{error}</p>}
          {success && <p role="status" className="mb-3 flex items-center gap-2 text-sm text-green-700"><CheckCircle2 size={16} />{success}</p>}
          <button
            type="button"
            onClick={() => void savePreferences()}
            disabled={loading || saving || preferences.length === 0}
            className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {saving ? "Saving…" : "Save notification preferences"}
          </button>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-100 px-6 py-4">
          <h2 className="font-semibold text-slate-900">Security Settings</h2>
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
              <h3 className="font-semibold text-slate-900">Change Password</h3>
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
