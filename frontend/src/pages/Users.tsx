import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Users as UsersIcon,
  Search,
  RefreshCw,
  Plus,
  Pencil,
  Power,
  PowerOff,
  ShieldCheck,
  UserCheck,
  UserX,
  MapPin,
  Trash2,
  AlertCircle,
  X,
} from "lucide-react";

import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";
import { useAuth } from "../context/AuthContext";
import ProfileAvatar from "../components/common/ProfileAvatar";
import ProfilePhotoManager from "../components/common/ProfilePhotoManager";

// ============================================================
// TYPES
// ============================================================

interface UserRecord {
  id: number;
  full_name: string;
  email: string;
  role_id: number;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  photo_url?: string | null;
}

interface UserListResponse {
  total: number;
  users: UserRecord[];
}

interface RoleOption {
  id: number;
  name: string;
}

interface RoleListResponse {
  roles: RoleOption[];
}

interface GeographicScope {
  id: number;
  country: string | null;
  state: string | null;
  district: string | null;
  city: string | null;
  created_at: string;
}

interface GeographicScopeForm {
  country: string;
  state: string;
  district: string;
  city: string;
}

const EMPTY_SCOPE: GeographicScopeForm = {
  country: "India",
  state: "",
  district: "",
  city: "",
};

interface UserFormData {
  full_name: string;
  email: string;
  password: string;
  role_id: number;
}

const EMPTY_FORM: UserFormData = {
  full_name: "",
  email: "",
  password: "",
  role_id: 0,
};

// ============================================================
// MAIN USERS PAGE
// ============================================================

export default function Users() {
  const { user } = useAuth();

  const [users, setUsers] = useState<UserRecord[]>([]);
  const [roles, setRoles] = useState<RoleOption[]>([]);
  const [total, setTotal] = useState(0);

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");

  const [loading, setLoading] = useState(true);
  const [rolesLoading, setRolesLoading] = useState(true);
  const [rolesError, setRolesError] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [selectedUser, setSelectedUser] =
    useState<UserRecord | null>(null);

  const [form, setForm] = useState<UserFormData>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [actionLoadingId, setActionLoadingId] =
    useState<number | null>(null);
  const [scopeUser, setScopeUser] = useState<UserRecord | null>(null);
  const [scopes, setScopes] = useState<GeographicScope[]>([]);
  const [scopeForm, setScopeForm] = useState<GeographicScopeForm>(EMPTY_SCOPE);
  const [scopeLoading, setScopeLoading] = useState(false);
  const [scopeSaving, setScopeSaving] = useState(false);
  const [scopeError, setScopeError] = useState("");

  // ----------------------------------------------------------
  // PERMISSIONS
  // ----------------------------------------------------------

  const isAdmin = user?.role?.toUpperCase() === "ADMIN";

  // ----------------------------------------------------------
  // FETCH USERS
  // ----------------------------------------------------------

  const fetchUsers = useCallback(async () => {
    try {
      const response = await api.get<UserListResponse>("/users", {
        params: {
          skip: 0,
          limit: 500,
        },
      });

      setError("");
      setUsers(response.data.users ?? []);
      setTotal(response.data.total ?? 0);
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, "Unable to load users."));
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchRoles = useCallback(async () => {
    try {
      const response = await api.get<RoleListResponse>("/users/roles");
      setRoles(response.data.roles ?? []);
      setRolesError("");
    } catch (err: unknown) {
      setRolesError(getApiErrorMessage(err, "Unable to load user roles."));
    } finally {
      setRolesLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isAdmin) {
      void Promise.resolve().then(() => {
        void fetchUsers();
        void fetchRoles();
      });
    }
  }, [fetchRoles, fetchUsers, isAdmin]);

  // ----------------------------------------------------------
  // STATISTICS
  // ----------------------------------------------------------

  const activeCount = users.filter(
    (item) => item.is_active
  ).length;

  const inactiveCount = users.filter(
    (item) => !item.is_active
  ).length;

  const adminCount = users.filter(
    (item) => item.role === "ADMIN"
  ).length;

  // ----------------------------------------------------------
  // SEARCH AND FILTER
  // ----------------------------------------------------------

  const filteredUsers = useMemo(() => {
    return users.filter((item) => {
      const query = search.trim().toLowerCase();

      const matchesSearch =
        !query ||
        item.full_name.toLowerCase().includes(query) ||
        item.email.toLowerCase().includes(query);

      const matchesRole =
        roleFilter === "ALL" ||
        item.role === roleFilter;

      const matchesStatus =
        statusFilter === "ALL" ||
        (statusFilter === "ACTIVE" && item.is_active) ||
        (statusFilter === "INACTIVE" && !item.is_active);

      return matchesSearch && matchesRole && matchesStatus;
    });
  }, [users, search, roleFilter, statusFilter]);

  // ----------------------------------------------------------
  // OPEN CREATE FORM
  // ----------------------------------------------------------

  const handleCreate = () => {
    setSelectedUser(null);
    const defaultRole =
      roles.find((role) => role.name === "EMPLOYEE") ?? roles[0];
    setForm({ ...EMPTY_FORM, role_id: defaultRole?.id ?? 0 });
    setError("");
    setSuccess("");
    setShowForm(true);
  };

  // ----------------------------------------------------------
  // OPEN EDIT FORM
  // ----------------------------------------------------------

  const handleEdit = (record: UserRecord) => {
    setSelectedUser(record);

    setForm({
      full_name: record.full_name,
      email: record.email,
      password: "",
      role_id: record.role_id,
    });

    setError("");
    setSuccess("");
    setShowForm(true);
  };

  // ----------------------------------------------------------
  // CLOSE FORM
  // ----------------------------------------------------------

  const handleCloseForm = () => {
    if (saving) return;

    setShowForm(false);
    setSelectedUser(null);
    setForm(EMPTY_FORM);
  };

  // ----------------------------------------------------------
  // HANDLE FORM INPUT
  // ----------------------------------------------------------

  const handleInputChange = (
    event: React.ChangeEvent<
      HTMLInputElement | HTMLSelectElement
    >
  ) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: name === "role_id" ? Number(value) : value,
    }));
  };

  // ----------------------------------------------------------
  // CREATE / UPDATE USER
  // ----------------------------------------------------------

  const handleSubmit = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    setError("");
    setSuccess("");

    if (!form.full_name.trim()) {
      setError("Please enter the user's full name.");
      return;
    }

    if (!form.email.trim()) {
      setError("Please enter the user's email address.");
      return;
    }

    if (!roles.some((role) => role.id === form.role_id)) {
      setError("Select a valid user role.");
      return;
    }

    if (!selectedUser && form.password.length < 8) {
      setError("Password must contain at least 8 characters.");
      return;
    }

    setSaving(true);

    try {
      if (selectedUser) {
        await api.put(`/users/${selectedUser.id}`, {
          full_name: form.full_name.trim(),
          email: form.email.trim().toLowerCase(),
          role_id: form.role_id,
        });

        setSuccess("User updated successfully.");
      } else {
        await api.post("/users", {
          full_name: form.full_name.trim(),
          email: form.email.trim().toLowerCase(),
          password: form.password,
          role_id: form.role_id,
        });

        setSuccess("User created successfully.");
      }

      setShowForm(false);
      setSelectedUser(null);
      setForm(EMPTY_FORM);

      setLoading(true);
      await fetchUsers();
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, "Unable to save user."));
    } finally {
      setSaving(false);
    }
  };

  // ----------------------------------------------------------
  // ACTIVATE / DEACTIVATE USER
  // ----------------------------------------------------------

  const handleStatusChange = async (record: UserRecord) => {
    if (record.id === user?.id) {
      setError("You cannot deactivate your own account.");
      return;
    }

    const action = record.is_active
      ? "deactivate"
      : "activate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} ${record.full_name}?`
    );

    if (!confirmed) return;

    setError("");
    setSuccess("");
    setActionLoadingId(record.id);

    try {
      await api.patch(`/users/${record.id}/status`, {
        is_active: !record.is_active,
      });

      setSuccess(
        `User ${action === "activate" ? "activated" : "deactivated"} successfully.`
      );

      setLoading(true);
      await fetchUsers();
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, `Unable to ${action} user.`));
    } finally {
      setActionLoadingId(null);
    }
  };

  // ----------------------------------------------------------
  // REGIONAL MANAGER GEOGRAPHIC SCOPES
  // ----------------------------------------------------------

  const openGeographicScopes = async (record: UserRecord) => {
    setScopeUser(record);
    setScopes([]);
    setScopeError("");
    setScopeLoading(true);
    try {
      const response = await api.get<{ scopes: GeographicScope[] }>(
        `/users/${record.id}/geographic-scopes`
      );
      setScopes(response.data.scopes ?? []);
    } catch (err: unknown) {
      setScopeError(getApiErrorMessage(err, "Unable to load geographical scopes."));
    } finally {
      setScopeLoading(false);
    }
  };

  const addGeographicScope = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!scopeUser) return;
    if (![scopeForm.country, scopeForm.state, scopeForm.district, scopeForm.city].some((value) => value.trim())) {
      setScopeError("Enter at least one geographical field.");
      return;
    }
    setScopeSaving(true);
    setScopeError("");
    try {
      await api.post(`/users/${scopeUser.id}/geographic-scopes`, {
        country: scopeForm.country.trim() || null,
        state: scopeForm.state.trim() || null,
        district: scopeForm.district.trim() || null,
        city: scopeForm.city.trim() || null,
      });
      const response = await api.get<{ scopes: GeographicScope[] }>(
        `/users/${scopeUser.id}/geographic-scopes`
      );
      setScopes(response.data.scopes ?? []);
      setScopeForm(EMPTY_SCOPE);
      setSuccess("Geographical scope assigned successfully.");
    } catch (err: unknown) {
      setScopeError(getApiErrorMessage(err, "Unable to assign geographical scope."));
    } finally {
      setScopeSaving(false);
    }
  };

  const removeGeographicScope = async (scope: GeographicScope) => {
    if (!scopeUser || !window.confirm("Remove this geographical access scope?")) return;
    setScopeSaving(true);
    setScopeError("");
    try {
      await api.delete(`/users/${scopeUser.id}/geographic-scopes/${scope.id}`);
      setScopes((previous) => previous.filter((item) => item.id !== scope.id));
      setSuccess("Geographical scope removed successfully.");
    } catch (err: unknown) {
      setScopeError(getApiErrorMessage(err, "Unable to remove geographical scope."));
    } finally {
      setScopeSaving(false);
    }
  };

  // ==========================================================
  // ACCESS CONTROL
  // ==========================================================

  if (!isAdmin) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-8 text-center">
        <ShieldCheck
          size={38}
          className="mx-auto text-red-500"
        />

        <h2 className="mt-3 text-lg font-semibold text-red-800">
          Access Restricted
        </h2>

        <p className="mt-2 text-sm text-red-700">
          Only administrators can manage application users.
        </p>
      </div>
    );
  }

  // ==========================================================
  // PAGE UI
  // ==========================================================

  return (
    <div className="space-y-6">

      {/* PAGE HEADING */}

      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            User Management
          </h1>

          <p className="mt-1 text-sm text-slate-500">
            Manage application users, roles and account access.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">

          <button
            type="button"
            onClick={() => {
              setLoading(true);
              void fetchUsers();
            }}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw
              size={16}
              className={loading ? "animate-spin" : ""}
            />
            Refresh
          </button>

          <button
            type="button"
            onClick={handleCreate}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-blue-700"
          >
            <Plus size={17} />
            Add User
          </button>

        </div>
      </div>

      {/* STATISTICS */}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">

        <StatCard
          title="Total Users"
          value={total}
          icon={<UsersIcon size={21} />}
        />

        <StatCard
          title="Active Users"
          value={activeCount}
          icon={<UserCheck size={21} />}
        />

        <StatCard
          title="Inactive Users"
          value={inactiveCount}
          icon={<UserX size={21} />}
        />

        <StatCard
          title="Administrators"
          value={adminCount}
          icon={<ShieldCheck size={21} />}
        />

      </div>

      {/* SUCCESS MESSAGE */}

      {success && (
        <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700">
          {success}
        </div>
      )}

      {/* ERROR MESSAGE */}

      {error && (
        <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertCircle size={19} className="mt-0.5 shrink-0" />

          <div className="flex-1">{error}</div>

          <button
            type="button"
            onClick={() => setError("")}
            aria-label="Dismiss error"
          >
            <X size={17} />
          </button>
        </div>
      )}

      {/* SEARCH AND FILTERS */}

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">

        <div className="flex flex-col gap-3 lg:flex-row">

          <div className="relative flex-1">
            <Search
              size={18}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />

            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search by name or email..."
              className="h-11 w-full rounded-lg border border-slate-200 bg-white pl-10 pr-4 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <select
            value={roleFilter}
            onChange={(event) => setRoleFilter(event.target.value)}
            className="h-11 rounded-lg border border-slate-200 bg-white px-4 text-sm text-slate-700 outline-none focus:border-blue-400"
          >
            <option value="ALL">All Roles</option>

            {roles.map((role) => (
              <option key={role.id} value={role.name}>
                {formatRole(role.name)}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            className="h-11 rounded-lg border border-slate-200 bg-white px-4 text-sm text-slate-700 outline-none focus:border-blue-400"
          >
            <option value="ALL">All Status</option>
            <option value="ACTIVE">Active</option>
            <option value="INACTIVE">Inactive</option>
          </select>

        </div>
      </div>

      {/* USER TABLE */}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">

        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <h2 className="font-semibold text-slate-900">
            User Directory
          </h2>

          <span className="text-xs text-slate-500">
            {filteredUsers.length} records shown
          </span>
        </div>

        {loading ? (

          <div className="flex items-center justify-center p-12 text-sm text-slate-500">
            <RefreshCw size={17} className="mr-2 animate-spin" />
            Loading users...
          </div>

        ) : filteredUsers.length === 0 ? (

          <div className="p-12 text-center">
            <UsersIcon
              size={36}
              className="mx-auto text-slate-300"
            />

            <p className="mt-3 font-medium text-slate-700">
              No users found
            </p>

            <p className="mt-1 text-sm text-slate-500">
              Try changing your search or filters.
            </p>
          </div>

        ) : (

          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left">

              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-4 font-semibold">User</th>
                  <th className="px-5 py-4 font-semibold">Role</th>
                  <th className="px-5 py-4 font-semibold">Status</th>
                  <th className="px-5 py-4 font-semibold">User ID</th>
                  <th className="px-5 py-4 font-semibold">Created</th>
                  <th className="px-5 py-4 font-semibold">Actions</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">

                {filteredUsers.map((record) => (

                  <tr
                    key={record.id}
                    className="transition hover:bg-slate-50"
                  >

                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <ProfileAvatar
                          fullName={record.full_name}
                          photoUrl={record.photo_url}
                          size="sm"
                        />
                        <div className="min-w-0">
                          <div className="font-medium text-slate-900">
                            {record.full_name}
                            {record.id === user?.id && (
                              <span className="ml-2 text-xs text-blue-600">
                                You
                              </span>
                            )}
                          </div>

                          <div className="mt-1 text-xs text-slate-500">
                            {record.email}
                          </div>
                        </div>
                      </div>
                    </td>

                    <td className="px-5 py-4">
                      <span className={`inline-flex rounded-full px-3 py-1 text-xs font-medium ${getRoleStyle(record.role)}`}>
                        {formatRole(record.role)}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <span
                        className={`inline-flex rounded-full px-3 py-1 text-xs font-medium ${
                          record.is_active
                            ? "bg-green-50 text-green-700"
                            : "bg-red-50 text-red-700"
                        }`}
                      >
                        {record.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>

                    <td className="px-5 py-4 text-sm text-slate-500">
                      #{record.id}
                    </td>

                    <td className="px-5 py-4 text-sm text-slate-500">
                      {new Date(record.created_at).toLocaleDateString()}
                    </td>

                    <td className="px-5 py-4">
                      <div className="flex items-center gap-2">

                        <button
                          type="button"
                          onClick={() => handleEdit(record)}
                          className="inline-flex items-center gap-2 rounded-lg bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                        >
                          <Pencil size={14} />
                          Edit
                        </button>

                        {record.role.toUpperCase() === "REGIONAL_MANAGER" && (
                          <button
                            type="button"
                            onClick={() => void openGeographicScopes(record)}
                            className="inline-flex items-center gap-2 rounded-lg bg-violet-50 px-3 py-2 text-xs font-semibold text-violet-700 hover:bg-violet-100"
                          >
                            <MapPin size={14} />
                            Regions
                          </button>
                        )}

                        <button
                          type="button"
                          onClick={() => void handleStatusChange(record)}
                          disabled={
                            actionLoadingId === record.id ||
                            record.id === user?.id
                          }
                          title={
                            record.id === user?.id
                              ? "You cannot deactivate your own account"
                              : record.is_active
                                ? "Deactivate user"
                                : "Activate user"
                          }
                          className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold disabled:cursor-not-allowed disabled:opacity-40 ${
                            record.is_active
                              ? "bg-red-50 text-red-700 hover:bg-red-100"
                              : "bg-green-50 text-green-700 hover:bg-green-100"
                          }`}
                        >
                          {actionLoadingId === record.id ? (
                            <RefreshCw size={14} className="animate-spin" />
                          ) : record.is_active ? (
                            <Power size={14} />
                          ) : (
                            <PowerOff size={14} />
                          )}

                          {record.is_active ? "Deactivate" : "Activate"}
                        </button>

                      </div>
                    </td>

                  </tr>

                ))}

              </tbody>
            </table>
          </div>

        )}
      </div>

      {/* CREATE / EDIT MODAL */}

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/50 p-4">

          <div className="my-auto w-full max-w-lg rounded-2xl bg-white shadow-xl">

            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  {selectedUser ? "Edit User" : "Create User"}
                </h2>

                <p className="mt-1 text-xs text-slate-500">
                  {selectedUser
                    ? "Update user information and permissions."
                    : "Add a new user to the IOFT CRM system."}
                </p>
              </div>

              <button
                type="button"
                onClick={handleCloseForm}
                disabled={saving}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5 p-6">

              {selectedUser && (
                <ProfilePhotoManager
                  fullName={selectedUser.full_name}
                  photoUrl={users.find((record) => record.id === selectedUser.id)
                    ? users.find((record) => record.id === selectedUser.id)?.photo_url
                    : selectedUser.photo_url}
                  uploadUrl={`/profile-photos/users/${selectedUser.id}`}
                  deleteUrl={`/profile-photos/users/${selectedUser.id}`}
                  onChanged={fetchUsers}
                />
              )}

              <div>
                <label className="mb-2 block text-sm font-medium text-slate-700">
                  Full Name *
                </label>

                <input
                  name="full_name"
                  type="text"
                  minLength={2}
                  maxLength={150}
                  required
                  value={form.full_name}
                  onChange={handleInputChange}
                  placeholder="Enter full name"
                  className="h-11 w-full rounded-lg border border-slate-200 px-4 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                />
              </div>

              <div>
                <label className="mb-2 block text-sm font-medium text-slate-700">
                  Email Address *
                </label>

                <input
                  name="email"
                  type="email"
                  required
                  value={form.email}
                  onChange={handleInputChange}
                  placeholder="name@example.com"
                  className="h-11 w-full rounded-lg border border-slate-200 px-4 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                />
              </div>

              {!selectedUser && (
                <div>
                  <label className="mb-2 block text-sm font-medium text-slate-700">
                    Password *
                  </label>

                  <input
                    name="password"
                    type="password"
                    required
                    minLength={8}
                    value={form.password}
                    onChange={handleInputChange}
                    placeholder="Minimum 8 characters"
                    className="h-11 w-full rounded-lg border border-slate-200 px-4 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                  />
                </div>
              )}

              <div>
                <label className="mb-2 block text-sm font-medium text-slate-700">
                  Assign Role *
                </label>

                <select
                  name="role_id"
                  required
                  value={form.role_id}
                  onChange={handleInputChange}
                  disabled={rolesLoading || roles.length === 0}
                  className="h-11 w-full rounded-lg border border-slate-200 bg-white px-4 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                >
                  {roles.map((role) => (
                    <option key={role.id} value={role.id}>
                      {formatRole(role.name)}
                    </option>
                  ))}
                </select>
                {rolesLoading && (
                  <p className="mt-1 text-xs text-slate-500">Loading available roles...</p>
                )}
                {!rolesLoading && roles.length === 0 && (
                  <p className="mt-1 text-xs text-red-600">No roles are available. User creation is disabled.</p>
                )}
                {rolesError && (
                  <p className="mt-1 text-xs text-red-600">{rolesError}</p>
                )}
              </div>

              <div className="rounded-lg border border-blue-100 bg-blue-50 p-3">
                <p className="text-xs text-blue-800">
                  User permissions are controlled by the assigned role.
                  Choose the role carefully.
                </p>
              </div>

              <div className="flex justify-end gap-3 border-t border-slate-100 pt-5">

                <button
                  type="button"
                  onClick={handleCloseForm}
                  disabled={saving}
                  className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {saving && (
                    <RefreshCw size={15} className="animate-spin" />
                  )}

                  {saving
                    ? "Saving..."
                    : selectedUser
                      ? "Update User"
                      : "Create User"}
                </button>

              </div>

            </form>
          </div>
        </div>
      )}

      {/* REGIONAL MANAGER GEOGRAPHIC SCOPE MODAL */}
      {scopeUser && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center overflow-y-auto bg-black/50 p-4">
          <div className="my-auto w-full max-w-2xl rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
              <div>
                <h2 className="text-lg font-bold text-slate-900">Geographical Access</h2>
                <p className="mt-1 text-xs text-slate-500">Assign permitted areas for {scopeUser.full_name}.</p>
              </div>
              <button type="button" onClick={() => setScopeUser(null)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Close geographical access">
                <X size={20} />
              </button>
            </div>
            <div className="space-y-5 p-6">
              {scopeError && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{scopeError}</div>}
              <form onSubmit={addGeographicScope} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {[
                  ["country", "Country"], ["state", "State / Union Territory"],
                  ["district", "District"], ["city", "City / Town"],
                ].map(([name, label]) => (
                  <label key={name} className="block text-sm font-medium text-slate-700">
                    {label}
                    <input
                      value={scopeForm[name as keyof GeographicScopeForm]}
                      onChange={(event) => setScopeForm((previous) => ({ ...previous, [name]: event.target.value }))}
                      maxLength={100}
                      placeholder={name === "country" ? "India" : `Optional ${label.toLowerCase()}`}
                      className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                    />
                  </label>
                ))}
                <div className="flex items-end sm:col-span-2">
                  <button type="submit" disabled={scopeSaving} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">
                    <Plus size={16} /> Add geographical scope
                  </button>
                </div>
              </form>
              <div>
                <h3 className="mb-3 text-sm font-semibold text-slate-800">Assigned areas</h3>
                {scopeLoading ? (
                  <div className="py-6 text-center text-sm text-slate-500">Loading assigned areas...</div>
                ) : scopes.length === 0 ? (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">No geographical scope assigned. This Regional Manager has no access to geographically restricted institution records.</div>
                ) : (
                  <div className="space-y-2">
                    {scopes.map((scope) => {
                      const location = [scope.city, scope.district, scope.state, scope.country].filter(Boolean).join(", ");
                      return (
                        <div key={scope.id} className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-3">
                          <div className="min-w-0">
                            <div className="font-medium text-slate-800">{location || "Unspecified location"}</div>
                            <div className="mt-1 text-xs text-slate-500">{[scope.country, scope.state, scope.district, scope.city].filter(Boolean).join(" · ")}</div>
                          </div>
                          <button type="button" disabled={scopeSaving} onClick={() => void removeGeographicScope(scope)} className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50">
                            <Trash2 size={14} /> Remove
                          </button>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
              <p className="text-xs text-slate-500">A scope can be defined at country, state, district or city level. More than one scope can be assigned. Access is restricted to records matching the assigned location.</p>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

// ============================================================
// REUSABLE STATISTICS CARD
// ============================================================

function StatCard({
  title,
  value,
  icon,
}: {
  title: string;
  value: number;
  icon: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-500">{title}</p>

        <div className="rounded-lg bg-blue-50 p-2.5 text-blue-600">
          {icon}
        </div>
      </div>

      <p className="mt-4 text-2xl font-bold text-slate-900">
        {value}
      </p>
    </div>
  );
}

// ============================================================
// ROLE HELPERS
// ============================================================

function formatRole(role: string): string {
  return role
    .split("_")
    .map((word) => word.charAt(0) + word.slice(1).toLowerCase())
    .join(" ");
}

function getRoleStyle(role: string): string {
  switch (role) {
    case "ADMIN":
      return "bg-purple-50 text-purple-700";

    case "MANAGEMENT":
      return "bg-blue-50 text-blue-700";

    case "EMPLOYEE":
      return "bg-green-50 text-green-700";

    case "TRAINER_COORDINATOR":
      return "bg-orange-50 text-orange-700";

    case "TRAINER":
      return "bg-slate-100 text-slate-700";

    default:
      return "bg-gray-100 text-gray-700";
  }
}