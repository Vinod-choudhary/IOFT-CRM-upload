import { useAuth } from "../context/AuthContext";
import { User, Mail, Shield, Hash, Lock } from "lucide-react";
import { useNavigate } from "react-router-dom";

export default function Profile() {
  const { user } = useAuth();
  const navigate = useNavigate();

  if (!user) {
    return (
      <div className="rounded-xl border bg-white p-6">
        Unable to load profile information.
      </div>
    );
  }

  const details = [
    {
      label: "Full Name",
      value: user.full_name,
      icon: User,
    },
    {
      label: "Email Address",
      value: user.email,
      icon: Mail,
    },
    {
      label: "Account Role",
      value: user.role.replaceAll("_", " "),
      icon: Shield,
    },
    {
      label: "User ID",
      value: String(user.id),
      icon: Hash,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          My Profile
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          View your personal account information.
        </p>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col items-center gap-4 border-b border-slate-100 pb-6 sm:flex-row">
          <div className="flex h-20 w-20 items-center justify-center rounded-full bg-blue-100 text-3xl font-bold text-blue-700">
            {user.full_name.charAt(0).toUpperCase()}
          </div>

          <div className="text-center sm:text-left">
            <h2 className="text-xl font-semibold text-slate-900">
              {user.full_name}
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              {user.email}
            </p>

            <span className="mt-2 inline-flex rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
              {user.role.replaceAll("_", " ")}
            </span>
          </div>
        </div>

        <div className="mt-6">
          <h3 className="mb-4 text-base font-semibold text-slate-800">
            Account Information
          </h3>

          <div className="grid gap-4 sm:grid-cols-2">
            {details.map((item) => {
              const Icon = item.icon;

              return (
                <div
                  key={item.label}
                  className="rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex items-center gap-2 text-sm text-slate-500">
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </div>

                  <p className="mt-2 font-medium text-slate-900">
                    {item.value}
                  </p>
                </div>
              );
            })}
          </div>
        </div>

        <div className="mt-6 flex flex-wrap gap-3 border-t border-slate-100 pt-6">
          <button
            type="button"
            onClick={() => navigate("/change-password")}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            <Lock className="h-4 w-4" />
            Change Password
          </button>
        </div>
      </section>
    </div>
  );
}