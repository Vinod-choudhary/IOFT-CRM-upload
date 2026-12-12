import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";

type TrainerType = "INTERNAL" | "EXTERNAL" | "FREELANCE";
type Proficiency = "BEGINNER" | "INTERMEDIATE" | "ADVANCED" | "EXPERT";
type Day = "MONDAY" | "TUESDAY" | "WEDNESDAY" | "THURSDAY" | "FRIDAY" | "SATURDAY" | "SUNDAY";

interface AvailableTrainerUser { id: number; full_name: string; email: string; }

interface Trainer {
  id: number;
  user_id: number | null;
  full_name: string;
  email: string | null;
  phone: string | null;
  trainer_type: TrainerType;
  qualification: string | null;
  experience_years: number;
  bio: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}
interface Skill {
  id: number; trainer_id: number; skill_name: string;
  proficiency_level: Proficiency | null; created_at: string;
}
interface Availability {
  id: number; trainer_id: number; day_of_week: Day;
  start_time: string; end_time: string; is_available: boolean;
  created_at: string; updated_at: string;
}
interface TrainerForm {
  full_name: string; email: string; phone: string; trainer_type: TrainerType;
  qualification: string; experience_years: string; bio: string; user_id: string;
}
const emptyForm: TrainerForm = {
  full_name: "", email: "", phone: "", trainer_type: "EXTERNAL",
  qualification: "", experience_years: "0", bio: "", user_id: "",
};
const days: Day[] = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"];
const inputClass = "mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100";
const labelClass = "block text-sm font-medium text-slate-700";

function messageFromError(error: unknown): string {
  const e = error as { response?: { data?: { detail?: string | { msg?: string }[] } }; message?: string };
  const detail = e.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((x) => x.msg || "Invalid input").join(", ");
  return e.message || "Something went wrong. Please try again.";
}
function formatDate(value: string) {
  return new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" });
}
function titleCase(value: string) {
  return value.toLowerCase().replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function Trainers() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();
  const userRole = (user?.role || "").trim().toUpperCase().replace(/[\s-]+/g, "_");
  const canManage = ["ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"].includes(userRole);

  const [trainers, setTrainers] = useState<Trainer[]>([]);
  const [availableUsers, setAvailableUsers] = useState<AvailableTrainerUser[]>([]);
  const [usersLoading, setUsersLoading] = useState(false);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [minExperience, setMinExperience] = useState("");
  const [maxExperience, setMaxExperience] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<Trainer | null>(null);
  const [form, setForm] = useState<TrainerForm>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [selected, setSelected] = useState<Trainer | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [availability, setAvailability] = useState<Availability[]>([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [skillName, setSkillName] = useState("");
  const [skillLevel, setSkillLevel] = useState<Proficiency | "">("INTERMEDIATE");
  const [editingSkill, setEditingSkill] = useState<Skill | null>(null);
  const [slotDay, setSlotDay] = useState<Day>("MONDAY");
  const [slotStart, setSlotStart] = useState("09:00");
  const [slotEnd, setSlotEnd] = useState("17:00");
  const [slotAvailable, setSlotAvailable] = useState(true);
  const [editingAvailability, setEditingAvailability] = useState<Availability | null>(null);
  const [savingChild, setSavingChild] = useState(false);
  const [notice, setNotice] = useState("");
  const handledTrainerDeepLink = useRef<string | null>(null);

  const fetchTrainers = useCallback(async () => {
    try {
      const params: Record<string, string | number | boolean> = { skip: 0, limit: 500 };
      if (typeFilter) params.trainer_type = typeFilter;
      if (statusFilter) params.is_active = statusFilter === "active";
      if (minExperience !== "") params.experience_min = Number(minExperience);
      if (maxExperience !== "") params.experience_max = Number(maxExperience);
      const { data } = await api.get("/trainers/", { params });
      setError("");
      setTrainers(data.trainers || []);
      setTotal(data.total ?? (data.trainers || []).length);
    } catch (e) { setError(messageFromError(e)); }
    finally { setLoading(false); }
  }, [typeFilter, statusFilter, minExperience, maxExperience]);

  useEffect(() => { void Promise.resolve().then(fetchTrainers); }, [fetchTrainers]);

  const visibleTrainers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return trainers;
    return trainers.filter((t) =>
      [t.full_name, t.email, t.phone, t.qualification, t.trainer_type]
        .some((v) => (v || "").toLowerCase().includes(q))
    );
  }, [trainers, search]);

  const fetchAvailableUsers = useCallback(async (currentTrainerId?: number) => {
    setUsersLoading(true);
    try {
      const { data } = await api.get("/trainers/available-users/", {
        params: currentTrainerId ? { current_trainer_id: currentTrainerId } : {},
      });
      setAvailableUsers(data.users || []);
    } catch (e) {
      setError(messageFromError(e));
      setAvailableUsers([]);
    } finally {
      setUsersLoading(false);
    }
  }, []);

  function openCreate() {
    if (!canManage) return;
    setEditing(null); setForm(emptyForm); setShowForm(true);
    setAvailableUsers([]);
  }
  function openEdit(trainer: Trainer) {
    if (!canManage) return;
    setEditing(trainer);
    setForm({
      full_name: trainer.full_name, email: trainer.email || "", phone: trainer.phone || "",
      trainer_type: trainer.trainer_type, qualification: trainer.qualification || "",
      experience_years: String(trainer.experience_years), bio: trainer.bio || "",
      user_id: trainer.user_id == null ? "" : String(trainer.user_id),
    });
    setShowForm(true);
    if (trainer.trainer_type === "INTERNAL") void fetchAvailableUsers(trainer.id);
  }
  async function submitTrainer(event: FormEvent) {
    event.preventDefault();
    if (!canManage) return;
    if (form.trainer_type === "INTERNAL" && !form.user_id) {
      setError("Select an existing, available TRAINER user account for an internal trainer.");
      return;
    }
    setSaving(true); setError("");
    const payload = {
      full_name: form.full_name.trim(),
      email: form.email.trim() || null,
      phone: form.phone.trim() || null,
      trainer_type: form.trainer_type,
      qualification: form.qualification.trim() || null,
      experience_years: Number(form.experience_years || 0),
      bio: form.bio.trim() || null,
      user_id: form.trainer_type === "INTERNAL" && form.user_id ? Number(form.user_id) : null,
    };
    try {
      if (editing) await api.put(`/trainers/${editing.id}`, payload);
      else await api.post("/trainers/", payload);
      setShowForm(false); setNotice(editing ? "Trainer profile updated." : "Trainer profile created.");
      await fetchTrainers();
      if (selected?.id === editing?.id) await openDetails(editing!.id);
    } catch (e) { setError(messageFromError(e)); }
    finally { setSaving(false); }
  }
  async function changeStatus(trainer: Trainer) {
    if (!canManage) return;
    const next = !trainer.is_active;
    if (!window.confirm(`${next ? "Activate" : "Deactivate"} ${trainer.full_name}?`)) return;
    try {
      await api.patch(`/trainers/${trainer.id}/status`, { is_active: next });
      setNotice(`Trainer ${next ? "activated" : "deactivated"}.`);
      await fetchTrainers();
      if (selected?.id === trainer.id) setSelected({ ...trainer, is_active: next });
    } catch (e) { setError(messageFromError(e)); }
  }
  const openDetails = useCallback(async (id: number) => {
    setDetailLoading(true); setDetailError(""); setSelected(trainers.find((t) => t.id === id) || null);
    try {
      const [trainerRes, skillRes, availabilityRes] = await Promise.all([
        api.get(`/trainers/${id}`),
        api.get("/trainers/skills/", { params: { trainer_id: id } }),
        api.get("/trainers/availability/", { params: { trainer_id: id } }),
      ]);
      setSelected(trainerRes.data);
      setSkills(skillRes.data.skills || []);
      setAvailability(availabilityRes.data.availability || []);
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setDetailLoading(false); }
  }, [trainers]);

  useEffect(() => {
    const trainerId = searchParams.get("trainerId");
    if (!trainerId) {
      handledTrainerDeepLink.current = null;
      return;
    }
    if (loading || handledTrainerDeepLink.current === trainerId) return;

    handledTrainerDeepLink.current = trainerId;
    void Promise.resolve().then(() => {
      void openDetails(Number(trainerId));
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete("trainerId");
      setSearchParams(nextParams, { replace: true });
    });
  }, [
    loading,
    openDetails,
    searchParams,
    setSearchParams,
    trainers,
  ]);
  async function addSkill(event: FormEvent) {
    event.preventDefault();
    if (!canManage) return; if (!selected || !skillName.trim()) return;
    setSavingChild(true); setDetailError("");
    try {
      const payload = {
        skill_name: skillName.trim(),
        proficiency_level: skillLevel || null,
      };
      if (editingSkill) {
        await api.put(`/trainers/skills/${editingSkill.id}`, payload);
      } else {
        await api.post("/trainers/skills/", {
          trainer_id: selected.id, ...payload,
        });
      }
      setSkillName(""); setSkillLevel("INTERMEDIATE");
      setEditingSkill(null);
      const { data } = await api.get("/trainers/skills/", { params: { trainer_id: selected.id } });
      setSkills(data.skills || []);
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setSavingChild(false); }
  }
  function editSkill(skill: Skill) {
    setEditingSkill(skill);
    setSkillName(skill.skill_name);
    setSkillLevel(skill.proficiency_level || "");
  }
  function cancelSkillEdit() {
    setEditingSkill(null);
    setSkillName("");
    setSkillLevel("INTERMEDIATE");
  }
  async function removeSkill(skill: Skill) {
    if (!canManage) return;
    if (!window.confirm(`Remove ${skill.skill_name}?`)) return;
    try {
      await api.delete(`/trainers/skills/${skill.id}`);
      setSkills((current) => current.filter((s) => s.id !== skill.id));
      if (editingSkill?.id === skill.id) cancelSkillEdit();
    } catch (e) { setDetailError(messageFromError(e)); }
  }
  async function addAvailability(event: FormEvent) {
    event.preventDefault();
    if (!canManage) return; if (!selected) return;
    setSavingChild(true); setDetailError("");
    try {
      const payload = {
        day_of_week: slotDay,
        start_time: slotStart, end_time: slotEnd, is_available: slotAvailable,
      };
      if (editingAvailability) {
        await api.put(`/trainers/availability/${editingAvailability.id}`, payload);
      } else {
        await api.post("/trainers/availability/", {
          trainer_id: selected.id, ...payload,
        });
      }
      setEditingAvailability(null);
      setSlotDay("MONDAY"); setSlotStart("09:00"); setSlotEnd("17:00");
      setSlotAvailable(true);
      const { data } = await api.get("/trainers/availability/", { params: { trainer_id: selected.id } });
      setAvailability(data.availability || []);
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setSavingChild(false); }
  }
  function editAvailability(slot: Availability) {
    setEditingAvailability(slot);
    setSlotDay(slot.day_of_week);
    setSlotStart(slot.start_time.slice(0, 5));
    setSlotEnd(slot.end_time.slice(0, 5));
    setSlotAvailable(slot.is_available);
  }
  function cancelAvailabilityEdit() {
    setEditingAvailability(null);
    setSlotDay("MONDAY"); setSlotStart("09:00"); setSlotEnd("17:00");
    setSlotAvailable(true);
  }
  async function removeAvailability(slot: Availability) {
    if (!canManage) return;
    if (!window.confirm(`Delete the ${titleCase(slot.day_of_week)} availability slot?`)) return;
    try {
      await api.delete(`/trainers/availability/${slot.id}`);
      setAvailability((current) => current.filter((a) => a.id !== slot.id));
      if (editingAvailability?.id === slot.id) cancelAvailabilityEdit();
    } catch (e) { setDetailError(messageFromError(e)); }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="text-sm font-medium text-blue-600">People &amp; resources</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">Trainer Management</h1>
          <p className="mt-1 text-sm text-slate-500">Manage trainer profiles, expertise and weekly availability.</p>
        </div>
        {canManage && <button onClick={openCreate} className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700">+ Add Trainer</button>}
      </div>

      {notice && <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"><span>{notice}</span><button onClick={() => setNotice("")}>×</button></div>}
      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Stat label="Total trainers" value={total} />
        <Stat label="Active trainers" value={trainers.filter((t) => t.is_active).length} />
        <Stat label="Inactive trainers" value={trainers.filter((t) => !t.is_active).length} />
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
          <div className="md:col-span-2"><label className={labelClass}>Search trainers</label><input className={inputClass} placeholder="Name, email, phone or qualification" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
          <div><label className={labelClass}>Trainer type</label><select className={inputClass} value={typeFilter} onChange={(e) => { setLoading(true); setTypeFilter(e.target.value); }}><option value="">All types</option><option value="INTERNAL">Internal</option><option value="EXTERNAL">External</option><option value="FREELANCE">Freelance</option></select></div>
          <div><label className={labelClass}>Status</label><select className={inputClass} value={statusFilter} onChange={(e) => { setLoading(true); setStatusFilter(e.target.value); }}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select></div>
          <div className="grid grid-cols-2 gap-2"><div><label className={labelClass}>Min. years</label><input type="number" min="0" className={inputClass} value={minExperience} onChange={(e) => { setLoading(true); setMinExperience(e.target.value); }} placeholder="0" /></div><div><label className={labelClass}>Max. years</label><input type="number" min="0" className={inputClass} value={maxExperience} onChange={(e) => { setLoading(true); setMaxExperience(e.target.value); }} placeholder="Any" /></div></div>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">Trainer directory</h2><span className="text-xs text-slate-500">{visibleTrainers.length} shown</span></div>
        {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading trainers…</div> :
          visibleTrainers.length === 0 ? <div className="p-10 text-center"><p className="font-medium text-slate-700">No trainers found</p><p className="mt-1 text-sm text-slate-500">Try changing your filters or add a trainer profile.</p></div> :
          <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">Trainer</th><th className="px-5 py-3">Type</th><th className="px-5 py-3">Experience</th><th className="px-5 py-3">Qualification</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{visibleTrainers.map((t) => <tr key={t.id} className="hover:bg-slate-50/70">
              <td className="px-5 py-4"><button onClick={() => void openDetails(t.id)} className="text-left font-semibold text-slate-900 hover:text-blue-700">{t.full_name}</button><p className="mt-1 text-xs text-slate-500">{t.email || "No email"}{t.phone ? ` · ${t.phone}` : ""}</p></td>
              <td className="px-5 py-4 text-slate-600">{titleCase(t.trainer_type)}</td><td className="px-5 py-4 text-slate-600">{t.experience_years} years</td><td className="px-5 py-4 text-slate-600">{t.qualification || "—"}</td>
              <td className="px-5 py-4"><Badge active={t.is_active} /></td>
              <td className="px-5 py-4"><div className="flex justify-end gap-3">{canManage && <><button onClick={() => openEdit(t)} className="font-medium text-blue-600 hover:text-blue-800">Edit</button><button onClick={() => void changeStatus(t)} className={`font-medium ${t.is_active ? "text-red-600" : "text-emerald-600"}`}>{t.is_active ? "Deactivate" : "Activate"}</button></>}</div></td>
            </tr>)}</tbody>
          </table></div>}
      </section>

      {showForm && <Modal title={editing ? "Edit trainer profile" : "Add trainer"} onClose={() => setShowForm(false)}>
        <form onSubmit={submitTrainer} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name *"><input required minLength={2} maxLength={150} className={inputClass} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
            <Field label="Trainer type *"><select className={inputClass} value={form.trainer_type} onChange={(e) => {
              const trainerType = e.target.value as TrainerType;
              setForm((current) => ({ ...current, trainer_type: trainerType, user_id: "" }));
              setAvailableUsers([]);
              if (trainerType === "INTERNAL") void fetchAvailableUsers(editing?.id);
            }}><option value="INTERNAL">Internal</option><option value="EXTERNAL">External</option><option value="FREELANCE">Freelance</option></select></Field>
            <Field label="Email"><input type="email" className={inputClass} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="Phone"><input minLength={7} maxLength={20} className={inputClass} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
            <Field label="Qualification"><input maxLength={255} className={inputClass} value={form.qualification} onChange={(e) => setForm({ ...form, qualification: e.target.value })} /></Field>
            <Field label="Experience (years)"><input type="number" min="0" step="1" className={inputClass} value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: e.target.value })} /></Field>
            {form.trainer_type === "INTERNAL" && (
              <Field label="Select CRM Trainer Account *">
                <select
                  required
                  className={inputClass}
                  value={form.user_id}
                  onChange={(e) => setForm((current) => ({ ...current, user_id: e.target.value }))}
                  disabled={usersLoading}
                >
                  <option value="">{usersLoading ? "Loading eligible trainer accounts..." : "Select a trainer account"}</option>
                  {availableUsers.map((user) => (
                    <option key={user.id} value={user.id}>
                      {user.full_name} — {user.email} (ID: {user.id})
                    </option>
                  ))}
                </select>
                {!usersLoading && availableUsers.length === 0 && (
                  <p className="mt-1 text-xs text-red-600">No eligible, unlinked active TRAINER accounts found. Create one in User Management first.</p>
                )}
              </Field>
            )}
          </div>
          <Field label="Professional summary"><textarea rows={3} maxLength={10000} className={inputClass} value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} /></Field>
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setShowForm(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700">Cancel</button><button disabled={saving} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">{saving ? "Saving…" : editing ? "Save changes" : "Create trainer"}</button></div>
        </form>
      </Modal>}

      {selected && <Modal title="Trainer profile" onClose={() => { setSelected(null); setSkills([]); setAvailability([]); cancelSkillEdit(); cancelAvailabilityEdit(); }} wide>
        {detailLoading ? <div className="p-8 text-center text-sm text-slate-500">Loading profile…</div> : <>
          {detailError && <div className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{detailError}</div>}
          <div className="flex flex-col justify-between gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-start">
            <div><div className="flex flex-wrap items-center gap-2"><h3 className="text-xl font-bold text-slate-900">{selected.full_name}</h3><Badge active={selected.is_active} /></div><p className="mt-1 text-sm text-slate-500">{titleCase(selected.trainer_type)} · {selected.experience_years} years experience</p><p className="mt-1 text-sm text-slate-600">{selected.email || "No email"}{selected.phone ? ` · ${selected.phone}` : ""}</p></div>
            {canManage && <button onClick={() => { setSelected(null); openEdit(selected); }} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">Edit profile</button>}
          </div>
          <div className="grid gap-4 py-4 sm:grid-cols-2"><Info label="Qualification" value={selected.qualification || "Not provided"} /><Info label="Linked user ID" value={selected.user_id == null ? "Not linked" : String(selected.user_id)} /><Info label="Created" value={formatDate(selected.created_at)} /><Info label="Professional summary" value={selected.bio || "Not provided"} /></div>
          <div className="grid gap-6 border-t border-slate-100 pt-5 lg:grid-cols-2">
            <div><h4 className="font-semibold text-slate-900">Skills &amp; proficiency</h4>
              {canManage && <form onSubmit={addSkill} className="mt-3 flex flex-col gap-2 sm:flex-row"><input required minLength={2} maxLength={150} className={inputClass + " mt-0 flex-1"} placeholder="e.g. Python, AI, Robotics" value={skillName} onChange={(e) => setSkillName(e.target.value)} /><select className={inputClass + " mt-0 sm:w-40"} value={skillLevel} onChange={(e) => setSkillLevel(e.target.value as Proficiency | "")}><option value="">Not specified</option><option value="BEGINNER">Beginner</option><option value="INTERMEDIATE">Intermediate</option><option value="ADVANCED">Advanced</option><option value="EXPERT">Expert</option></select><button disabled={savingChild || !selected.is_active} className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">{editingSkill ? "Save skill" : "Add"}</button>{editingSkill && <button type="button" onClick={cancelSkillEdit} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700">Cancel</button>}</form>}
              <div className="mt-3 space-y-2">{skills.length ? skills.map((s) => <div key={s.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2"><div><p className="text-sm font-medium text-slate-800">{s.skill_name}</p><p className="text-xs text-slate-500">{s.proficiency_level ? titleCase(s.proficiency_level) : "Level not specified"}</p></div>{canManage && <div className="flex gap-3"><button disabled={!selected.is_active} onClick={() => editSkill(s)} className="text-xs font-medium text-blue-600 disabled:opacity-40">Edit</button><button onClick={() => void removeSkill(s)} className="text-xs font-medium text-red-600">Remove</button></div>}</div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No skills added yet.</p>}</div>
            </div>
            <div><h4 className="font-semibold text-slate-900">Weekly availability</h4>
              {canManage && <form onSubmit={addAvailability} className="mt-3 grid grid-cols-2 gap-2"><select className={inputClass + " mt-0 col-span-2"} value={slotDay} onChange={(e) => setSlotDay(e.target.value as Day)}>{days.map((d) => <option key={d} value={d}>{titleCase(d)}</option>)}</select><Field label="From"><input required type="time" className={inputClass} value={slotStart} onChange={(e) => setSlotStart(e.target.value)} /></Field><Field label="To"><input required type="time" className={inputClass} value={slotEnd} onChange={(e) => setSlotEnd(e.target.value)} /></Field><label className="col-span-2 flex items-center gap-2 text-sm text-slate-600"><input type="checkbox" checked={slotAvailable} onChange={(e) => setSlotAvailable(e.target.checked)} /> Available during this slot</label><button disabled={savingChild || !selected.is_active || slotStart >= slotEnd} className="col-span-2 rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">{editingAvailability ? "Save availability" : "Add availability"}</button>{editingAvailability && <button type="button" onClick={cancelAvailabilityEdit} className="col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700">Cancel edit</button>}</form>}
              <div className="mt-3 space-y-2">{availability.length ? availability.map((a) => <div key={a.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2"><div><p className="text-sm font-medium text-slate-800">{titleCase(a.day_of_week)} · {a.start_time.slice(0,5)}–{a.end_time.slice(0,5)}</p><p className="text-xs text-slate-500">{a.is_available ? "Available" : "Unavailable"}</p></div>{canManage && <div className="flex gap-3"><button disabled={!selected.is_active} onClick={() => editAvailability(a)} className="text-xs font-medium text-blue-600 disabled:opacity-40">Edit</button><button onClick={() => void removeAvailability(a)} className="text-xs font-medium text-red-600">Delete</button></div>}</div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No availability recorded.</p>}</div>
            </div>
          </div>
        </>}
      </Modal>}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold text-slate-900">{value}</p></div>;
}
function Badge({ active }: { active: boolean }) {
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}`}>{active ? "Active" : "Inactive"}</span>;
}
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className={labelClass}>{label}{children}</label>;
}
function Info({ label, value }: { label: string; value: string }) {
  return <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{label}</p><p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">{value}</p></div>;
}
function Modal({ title, children, onClose, wide = false }: { title: string; children: React.ReactNode; onClose: () => void; wide?: boolean }) {
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-3 sm:p-6" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
    <div className={`max-h-[92vh] w-full overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl sm:p-6 ${wide ? "max-w-5xl" : "max-w-2xl"}`}>
      <div className="mb-5 flex items-center justify-between"><h2 className="text-lg font-bold text-slate-900">{title}</h2><button onClick={onClose} aria-label="Close" className="rounded-lg px-2 py-1 text-2xl leading-none text-slate-400 hover:bg-slate-100">×</button></div>
      {children}
    </div>
  </div>;
}
