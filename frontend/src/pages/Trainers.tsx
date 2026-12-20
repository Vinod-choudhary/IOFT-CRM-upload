import RecordDocumentsPanel from "../components/documents/RecordDocumentsPanel";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import ProfileAvatar from "../components/common/ProfileAvatar";
import ProfilePhotoManager from "../components/common/ProfilePhotoManager";

type TrainerType = "INTERNAL" | "EXTERNAL" | "FREELANCE";
type Proficiency = "BEGINNER" | "INTERMEDIATE" | "ADVANCED" | "EXPERT";
type Day = "MONDAY" | "TUESDAY" | "WEDNESDAY" | "THURSDAY" | "FRIDAY" | "SATURDAY" | "SUNDAY";

interface AvailableTrainerUser { id: number; full_name: string; email: string; }

interface Trainer {
  id: number;
  trainer_code: string;
  user_id?: number | null;
  full_name: string;
  photo_url?: string | null;
  email: string | null;
  phone: string | null;
  alternate_phone?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  address?: string | null;
  organisation?: string | null;
  designation?: string | null;
  trainer_type: TrainerType;
  qualification: string | null;
  experience_years: number;
  bio: string | null;
  is_active: boolean;
  lifecycle_status: "ACTIVE" | "INACTIVE" | "ARCHIVED";
  linked_user_name?: string | null;
  linked_user_email?: string | null;
  linked_user_role?: string | null;
  linked_user_is_active?: boolean | null;
  skills?: Skill[];
  availability?: Availability[];
  created_at: string;
  updated_at: string;
}
interface Skill {
  id: number; trainer_id: number; skill_name: string;
  technical_domain?: string | null;
  proficiency_level: Proficiency | null; created_at: string;
}
interface Availability {
  id: number; trainer_id: number; day_of_week: Day;
  start_time: string; end_time: string; is_available: boolean;
  created_at: string; updated_at: string;
}
type TrainerDocumentType = "RESUME" | "QUALIFICATION_CERTIFICATE" | "PROFESSIONAL_CERTIFICATION" | "OTHER";
interface TrainerDocument {
  id: number;
  trainer_id: number;
  document_type: TrainerDocumentType;
  original_filename: string;
  file_format: string;
  file_size: number;
  mime_type: string;
  uploaded_by_id: number;
  uploaded_at: string;
}
type QualificationType = "QUALIFICATION" | "CERTIFICATION";
interface Qualification {
  id: number;
  trainer_id: number;
  record_type: QualificationType;
  title: string;
  issuing_organisation?: string | null;
  credential_number?: string | null;
  issued_on?: string | null;
  expires_on?: string | null;
  notes?: string | null;
  created_at: string;
}
interface Assignment {
  id: number;
  assignment_title: string;
  start_date: string;
  end_date?: string | null;
  assignment_status: string;
  training_program_id: number;
}
interface TrainerActivity {
  id: number;
  action: string;
  description?: string | null;
  actor_id?: number | null;
  created_at: string;
}
interface TrainerForm {
  full_name: string; email: string; phone: string; alternate_phone: string;
  city: string; state: string; country: string; address: string;
  organisation: string; designation: string; trainer_type: TrainerType;
  qualification: string; experience_years: string; bio: string; user_id: string;
}
const emptyForm: TrainerForm = {
  full_name: "", email: "", phone: "", alternate_phone: "",
  city: "", state: "", country: "", address: "",
  organisation: "", designation: "", trainer_type: "EXTERNAL",
  qualification: "", experience_years: "0", bio: "", user_id: "",
};
const PAGE_SIZE = 50;
const days: Day[] = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"];
const documentTypes: TrainerDocumentType[] = ["RESUME", "QUALIFICATION_CERTIFICATE", "PROFESSIONAL_CERTIFICATION", "OTHER"];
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
  const canUploadDocuments = canManage || userRole === "TRAINER";
  const isTrainerSelfService = userRole === "TRAINER";

  const [trainers, setTrainers] = useState<Trainer[]>([]);
  const [availableUsers, setAvailableUsers] = useState<AvailableTrainerUser[]>([]);
  const [usersLoading, setUsersLoading] = useState(false);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [typeFilter, setTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("ACTIVE");
  const [locationFilter, setLocationFilter] = useState("");
  const [skillFilter, setSkillFilter] = useState("");
  const [domainFilter, setDomainFilter] = useState("");
  const [availabilityFilter, setAvailabilityFilter] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortOrder, setSortOrder] = useState("desc");
  const [minExperience, setMinExperience] = useState("");
  const [maxExperience, setMaxExperience] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<Trainer | null>(null);
  const [form, setForm] = useState<TrainerForm>(emptyForm);
  const [createLinkedUser, setCreateLinkedUser] = useState(false);
  const [linkedUserPassword, setLinkedUserPassword] = useState("");
  const [linkedUserPasswordConfirmation, setLinkedUserPasswordConfirmation] = useState("");
  const [saving, setSaving] = useState(false);
  const [selected, setSelected] = useState<Trainer | null>(null);
  const profileRequestId = useRef(0);
  const selfProfileAutoOpenAttempted = useRef(false);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [availability, setAvailability] = useState<Availability[]>([]);
  const [qualifications, setQualifications] = useState<Qualification[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [activity, setActivity] = useState<TrainerActivity[]>([]);
  const [documents, setDocuments] = useState<TrainerDocument[]>([]);
  const [documentsLoading, setDocumentsLoading] = useState(false);
  const [documentSaving, setDocumentSaving] = useState(false);
  const [documentActionId, setDocumentActionId] = useState<number | null>(null);
  const [documentType, setDocumentType] = useState<TrainerDocumentType>("RESUME");
  const [documentFile, setDocumentFile] = useState<File | null>(null);
  const documentInput = useRef<HTMLInputElement | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [skillName, setSkillName] = useState("");
  const [skillDomain, setSkillDomain] = useState("");
  const [skillLevel, setSkillLevel] = useState<Proficiency | "">("INTERMEDIATE");
  const [editingSkill, setEditingSkill] = useState<Skill | null>(null);
  const [slotDay, setSlotDay] = useState<Day>("MONDAY");
  const [slotStart, setSlotStart] = useState("09:00");
  const [slotEnd, setSlotEnd] = useState("17:00");
  const [slotAvailable, setSlotAvailable] = useState(true);
  const [editingAvailability, setEditingAvailability] = useState<Availability | null>(null);
  const [savingChild, setSavingChild] = useState(false);
  const [qualificationType, setQualificationType] = useState<QualificationType>("QUALIFICATION");
  const [qualificationTitle, setQualificationTitle] = useState("");
  const [qualificationOrganisation, setQualificationOrganisation] = useState("");
  const [qualificationCredential, setQualificationCredential] = useState("");
  const [qualificationIssuedOn, setQualificationIssuedOn] = useState("");
  const [qualificationExpiresOn, setQualificationExpiresOn] = useState("");
  const [qualificationNotes, setQualificationNotes] = useState("");
  const [editingQualification, setEditingQualification] = useState<Qualification | null>(null);
  const [notice, setNotice] = useState("");
  const handledTrainerDeepLink = useRef<string | null>(null);

  const fetchTrainers = useCallback(async () => {
    try {
      if (isTrainerSelfService) {
        const { data } = await api.get("/trainers/me");
        setError("");
        setTrainers([data]);
        setTotal(1);
        return;
      }
      const params: Record<string, string | number | boolean> = {
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      };
      if (search.trim()) params.search = search.trim();
      if (typeFilter) params.trainer_type = typeFilter;
      if (statusFilter) params.lifecycle_status = statusFilter;
      if (locationFilter.trim()) params.location = locationFilter.trim();
      if (skillFilter.trim()) params.skill_name = skillFilter.trim();
      if (domainFilter.trim()) params.technical_domain = domainFilter.trim();
      if (availabilityFilter) params.availability_is_available = availabilityFilter === "available";
      if (minExperience !== "") params.experience_min = Number(minExperience);
      if (maxExperience !== "") params.experience_max = Number(maxExperience);
      params.sort_by = sortBy;
      params.sort_order = sortOrder;
      const { data } = await api.get("/trainers/", { params });
      setError("");
      setTrainers(data.trainers || []);
      const resultTotal = data.total ?? (data.trainers || []).length;
      setTotal(resultTotal);
      if (page > 0 && page * PAGE_SIZE >= resultTotal) {
        setPage(Math.max(0, Math.ceil(resultTotal / PAGE_SIZE) - 1));
      }
    } catch (e) { setError(messageFromError(e)); }
    finally { setLoading(false); }
  }, [page, search, typeFilter, statusFilter, locationFilter, skillFilter, domainFilter, availabilityFilter, minExperience, maxExperience, sortBy, sortOrder, isTrainerSelfService]);

  useEffect(() => { void Promise.resolve().then(fetchTrainers); }, [fetchTrainers]);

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
    setCreateLinkedUser(false);
    setLinkedUserPassword("");
    setLinkedUserPasswordConfirmation("");
    void fetchAvailableUsers();
  }
  function openEdit(trainer: Trainer) {
    if (!canManage) return;
    setEditing(trainer);
    setForm({
      full_name: trainer.full_name, email: trainer.email || "", phone: trainer.phone || "",
      alternate_phone: trainer.alternate_phone || "",
      city: trainer.city || "", state: trainer.state || "", country: trainer.country || "",
      address: trainer.address || "", organisation: trainer.organisation || "",
      designation: trainer.designation || "",
      trainer_type: trainer.trainer_type, qualification: trainer.qualification || "",
      experience_years: String(trainer.experience_years), bio: trainer.bio || "",
      user_id: trainer.user_id == null ? "" : String(trainer.user_id),
    });
    setShowForm(true);
    setCreateLinkedUser(false);
    setLinkedUserPassword("");
    setLinkedUserPasswordConfirmation("");
    void fetchAvailableUsers(trainer.id);
  }
  async function submitTrainer(event: FormEvent) {
    event.preventDefault();
    if (!canManage) return;
    setSaving(true); setError("");
    const payload = {
      full_name: form.full_name.trim(),
      email: form.email.trim() || null,
      phone: form.phone.trim() || null,
      alternate_phone: form.alternate_phone.trim() || null,
      city: form.city.trim() || null,
      state: form.state.trim() || null,
      country: form.country.trim() || null,
      address: form.address.trim() || null,
      organisation: form.organisation.trim() || null,
      designation: form.designation.trim() || null,
      trainer_type: form.trainer_type,
      qualification: form.qualification.trim() || null,
      experience_years: Number(form.experience_years || 0),
      bio: form.bio.trim() || null,
      user_id: form.user_id ? Number(form.user_id) : null,
      create_linked_user: !editing && createLinkedUser,
      linked_user_password: !editing && createLinkedUser ? linkedUserPassword : null,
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
      if (selected?.id === trainer.id) setSelected({ ...trainer, is_active: next, lifecycle_status: next ? "ACTIVE" : "INACTIVE" });
    } catch (e) { setError(messageFromError(e)); }
  }
  async function changeLifecycle(trainer: Trainer, lifecycleStatus: "ACTIVE" | "ARCHIVED") {
    if (!canManage) return;
    const archive = lifecycleStatus === "ARCHIVED";
    const reason = archive ? window.prompt("Reason for archiving this trainer profile (optional):") : null;
    if (archive && reason === null) return;
    if (!window.confirm(`${archive ? "Archive" : "Restore"} ${trainer.full_name}?`)) return;
    try {
      await api.patch(`/trainers/${trainer.id}/lifecycle`, {
        lifecycle_status: lifecycleStatus,
        archive_reason: archive ? reason || null : null,
      });
      setNotice(`Trainer ${archive ? "archived" : "restored"}.`);
      await fetchTrainers();
      if (selected?.id === trainer.id) {
        setSelected({ ...trainer, is_active: lifecycleStatus === "ACTIVE", lifecycle_status: lifecycleStatus });
      }
    } catch (e) { setError(messageFromError(e)); }
  }
  const closeProfile = useCallback(() => {
    profileRequestId.current += 1;
    setSelected(null);
    setSkills([]);
    setAvailability([]);
    setQualifications([]);
    setAssignments([]);
    setActivity([]);
    setDocuments([]);
    setDocumentsLoading(false);
    setDetailLoading(false);
    setDetailError("");
    cancelSkillEdit();
    cancelAvailabilityEdit();
    cancelQualificationEdit();
  }, []);

  const openDetails = useCallback(async (id: number) => {
    const requestId = ++profileRequestId.current;
    if (isTrainerSelfService) selfProfileAutoOpenAttempted.current = true;
    setDetailLoading(true); setDetailError(""); setSelected(trainers.find((t) => t.id === id) || null);
    setDocuments([]);
    setDocumentsLoading(true);
    try {
      const trainerPath = isTrainerSelfService ? "/trainers/me" : `/trainers/${id}`;
      const skillsPath = isTrainerSelfService ? "/trainers/me/skills/" : "/trainers/skills/";
      const availabilityPath = isTrainerSelfService ? "/trainers/me/availability/" : "/trainers/availability/";
      const documentsPath = isTrainerSelfService ? "/trainers/me/documents" : `/trainers/${id}/documents`;
      const qualificationsPath = isTrainerSelfService ? "/trainers/me/qualifications" : `/trainers/${id}/qualifications`;
      const assignmentsPath = isTrainerSelfService ? "/trainers/me/assignments" : "/training/assignments";
      const activityPath = isTrainerSelfService ? "/trainers/me/activity" : `/trainers/${id}/activity`;
      const [trainerRes, skillRes, availabilityRes, qualificationRes, assignmentRes, activityRes] = await Promise.all([
        api.get(trainerPath),
        api.get(skillsPath, isTrainerSelfService ? undefined : { params: { trainer_id: id } }),
        api.get(availabilityPath, isTrainerSelfService ? undefined : { params: { trainer_id: id } }),
        api.get(qualificationsPath),
        api.get(assignmentsPath, isTrainerSelfService ? undefined : { params: { trainer_id: id, limit: 100 } }),
        api.get(activityPath, { params: { limit: 100 } }),
      ]);
      if (requestId !== profileRequestId.current) return;
      setSelected(trainerRes.data);
      setSkills(skillRes.data.skills || []);
      setAvailability(availabilityRes.data.availability || []);
      setQualifications(qualificationRes.data || []);
      setAssignments(assignmentRes.data.assignments || []);
      setActivity(activityRes.data.records || []);
      const { data: documentData } = await api.get(documentsPath);
      if (requestId !== profileRequestId.current) return;
      setDocuments(documentData || []);
      setDetailError("");
    } catch (e) {
      if (requestId === profileRequestId.current) {
        setDetailError(messageFromError(e));
      }
    } finally {
      if (requestId === profileRequestId.current) {
        setDocumentsLoading(false);
        setDetailLoading(false);
      }
    }
  }, [isTrainerSelfService, trainers]);

  useEffect(() => {
    if (
      isTrainerSelfService
      && !loading
      && !selected
      && trainers[0]
      && !selfProfileAutoOpenAttempted.current
    ) {
      selfProfileAutoOpenAttempted.current = true;
      void openDetails(trainers[0].id);
    }
  }, [isTrainerSelfService, loading, openDetails, selected, trainers]);

  useEffect(() => {
    if (!selected && !showForm) return;

    function handleEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      if (selected) closeProfile();
      else setShowForm(false);
    }

    window.addEventListener("keydown", handleEscape, true);
    return () => window.removeEventListener("keydown", handleEscape, true);
  }, [closeProfile, selected, showForm]);

  async function uploadDocument(event: FormEvent) {
    event.preventDefault();
    if (!canUploadDocuments || !selected || !documentFile) return;
    setDocumentSaving(true);
    setDetailError("");
    try {
      await api.post(
        isTrainerSelfService ? "/trainers/me/documents" : `/trainers/${selected.id}/documents`,
        documentFile,
        {
          params: { document_type: documentType, filename: documentFile.name },
          headers: { "Content-Type": documentFile.type || "application/octet-stream" },
        },
      );
      setDocumentFile(null);
      if (documentInput.current) documentInput.current.value = "";
      const documentPath = isTrainerSelfService ? "/trainers/me/documents" : `/trainers/${selected.id}/documents`;
      const { data } = await api.get(documentPath);
      setDocuments(data || []);
      setNotice("Trainer document uploaded.");
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setDocumentSaving(false); }
  }

  async function downloadDocument(document: TrainerDocument) {
    if (!selected) return;
    setDocumentActionId(document.id);
    setDetailError("");
    try {
      const { data } = await api.get(
        isTrainerSelfService
          ? `/trainers/me/documents/${document.id}/download`
          : `/trainers/${selected.id}/documents/${document.id}/download`,
        { responseType: "blob" },
      );
      const url = URL.createObjectURL(data);
      const anchor = window.document.createElement("a");
      anchor.href = url;
      anchor.download = document.original_filename;
      anchor.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setDocumentActionId(null); }
  }

  async function removeDocument(document: TrainerDocument) {
    if (!canManage || !selected) return;
    if (!window.confirm(`Delete ${document.original_filename}?`)) return;
    setDocumentActionId(document.id);
    setDetailError("");
    try {
      await api.delete(`/trainers/${selected.id}/documents/${document.id}`);
      setDocuments((current) => current.filter((item) => item.id !== document.id));
      setNotice("Trainer document deleted.");
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setDocumentActionId(null); }
  }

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
        technical_domain: skillDomain.trim() || null,
        proficiency_level: skillLevel || null,
      };
      if (editingSkill) {
        await api.put(`/trainers/skills/${editingSkill.id}`, payload);
      } else {
        await api.post("/trainers/skills/", {
          trainer_id: selected.id, ...payload,
        });
      }
      setSkillName(""); setSkillDomain(""); setSkillLevel("INTERMEDIATE");
      setEditingSkill(null);
      const { data } = await api.get("/trainers/skills/", { params: { trainer_id: selected.id } });
      setSkills(data.skills || []);
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setSavingChild(false); }
  }
  function editSkill(skill: Skill) {
    setEditingSkill(skill);
    setSkillName(skill.skill_name);
    setSkillDomain(skill.technical_domain || "");
    setSkillLevel(skill.proficiency_level || "");
  }
  function cancelSkillEdit() {
    setEditingSkill(null);
    setSkillName("");
    setSkillDomain("");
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
  async function saveQualification(event: FormEvent) {
    event.preventDefault();
    if (!canManage || !selected || !qualificationTitle.trim()) return;
    setSavingChild(true);
    setDetailError("");
    const payload = {
      record_type: qualificationType,
      title: qualificationTitle.trim(),
      issuing_organisation: qualificationOrganisation.trim() || null,
      credential_number: qualificationCredential.trim() || null,
      issued_on: qualificationIssuedOn || null,
      expires_on: qualificationExpiresOn || null,
      notes: qualificationNotes.trim() || null,
    };
    try {
      if (editingQualification) {
        await api.put(`/trainers/qualifications/${editingQualification.id}`, payload);
      } else {
        await api.post("/trainers/qualifications/", { trainer_id: selected.id, ...payload });
      }
      cancelQualificationEdit();
      const { data } = await api.get(`/trainers/${selected.id}/qualifications`);
      setQualifications(data || []);
    } catch (e) { setDetailError(messageFromError(e)); }
    finally { setSavingChild(false); }
  }
  function editQualification(record: Qualification) {
    setEditingQualification(record);
    setQualificationType(record.record_type);
    setQualificationTitle(record.title);
    setQualificationOrganisation(record.issuing_organisation || "");
    setQualificationCredential(record.credential_number || "");
    setQualificationIssuedOn(record.issued_on || "");
    setQualificationExpiresOn(record.expires_on || "");
    setQualificationNotes(record.notes || "");
  }
  function cancelQualificationEdit() {
    setEditingQualification(null);
    setQualificationType("QUALIFICATION");
    setQualificationTitle("");
    setQualificationOrganisation("");
    setQualificationCredential("");
    setQualificationIssuedOn("");
    setQualificationExpiresOn("");
    setQualificationNotes("");
  }
  async function removeQualification(record: Qualification) {
    if (!canManage || !selected) return;
    if (!window.confirm(`Delete ${record.title}?`)) return;
    try {
      await api.delete(`/trainers/qualifications/${record.id}`);
      setQualifications((current) => current.filter((item) => item.id !== record.id));
      if (editingQualification?.id === record.id) cancelQualificationEdit();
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
        <Stat label="Active on this page" value={trainers.filter((t) => t.is_active).length} />
        <Stat label="Inactive on this page" value={trainers.filter((t) => !t.is_active).length} />
      </div>

      {!isTrainerSelfService && <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="md:col-span-2"><label className={labelClass}>Search trainers</label><input className={inputClass} placeholder="Name, email, ID, phone, skill or qualification" value={search} onChange={(e) => { setLoading(true); setPage(0); setSearch(e.target.value); }} /></div>
          <div><label className={labelClass}>Trainer type</label><select className={inputClass} value={typeFilter} onChange={(e) => { setLoading(true); setPage(0); setTypeFilter(e.target.value); }}><option value="">All types</option><option value="INTERNAL">Internal</option><option value="EXTERNAL">External</option><option value="FREELANCE">Freelance</option></select></div>
          <div><label className={labelClass}>Lifecycle status</label><select className={inputClass} value={statusFilter} onChange={(e) => { setLoading(true); setPage(0); setStatusFilter(e.target.value); }}><option value="">All statuses</option><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option><option value="ARCHIVED">Archived</option></select></div>
          <div><label className={labelClass}>Location</label><input className={inputClass} value={locationFilter} onChange={(e) => { setLoading(true); setPage(0); setLocationFilter(e.target.value); }} placeholder="City, state or country" /></div>
          <div><label className={labelClass}>Skill</label><input className={inputClass} value={skillFilter} onChange={(e) => { setLoading(true); setPage(0); setSkillFilter(e.target.value); }} placeholder="e.g. Python" /></div>
          <div><label className={labelClass}>Technical domain</label><input className={inputClass} value={domainFilter} onChange={(e) => { setLoading(true); setPage(0); setDomainFilter(e.target.value); }} placeholder="e.g. Robotics" /></div>
          <div><label className={labelClass}>Availability</label><select className={inputClass} value={availabilityFilter} onChange={(e) => { setLoading(true); setPage(0); setAvailabilityFilter(e.target.value); }}><option value="">Any availability</option><option value="available">Available slots</option><option value="unavailable">Unavailable slots</option></select></div>
          <div className="grid grid-cols-2 gap-2"><div><label className={labelClass}>Min. years</label><input type="number" min="0" className={inputClass} value={minExperience} onChange={(e) => { setLoading(true); setPage(0); setMinExperience(e.target.value); }} placeholder="0" /></div><div><label className={labelClass}>Max. years</label><input type="number" min="0" className={inputClass} value={maxExperience} onChange={(e) => { setLoading(true); setPage(0); setMaxExperience(e.target.value); }} placeholder="Any" /></div></div>
          <div><label className={labelClass}>Sort by</label><select className={inputClass} value={sortBy} onChange={(e) => { setLoading(true); setPage(0); setSortBy(e.target.value); }}><option value="created_at">Date added</option><option value="full_name">Name</option><option value="trainer_code">Trainer ID</option><option value="experience_years">Experience</option><option value="city">Location</option></select></div>
          <div><label className={labelClass}>Order</label><select className={inputClass} value={sortOrder} onChange={(e) => { setLoading(true); setPage(0); setSortOrder(e.target.value); }}><option value="desc">Descending</option><option value="asc">Ascending</option></select></div>
        </div>
      </section>}

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">Trainer directory</h2><span className="text-xs text-slate-500">{total} results</span></div>
        {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading trainers…</div> :
          trainers.length === 0 ? <div className="p-10 text-center"><p className="font-medium text-slate-700">No trainers found</p><p className="mt-1 text-sm text-slate-500">Try changing your filters or add a trainer profile.</p></div> :
          <div className="overflow-x-auto"><table className="w-full min-w-[1180px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">Trainer ID / Name</th><th className="px-5 py-3">Type</th><th className="px-5 py-3">Primary expertise</th><th className="px-5 py-3">Skills</th><th className="px-5 py-3">Experience</th><th className="px-5 py-3">Location</th><th className="px-5 py-3">Availability</th><th className="px-5 py-3">CRM account</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{trainers.map((t) => <tr key={t.id} className="hover:bg-slate-50/70">
              <td className="px-5 py-4"><div className="flex items-center gap-3"><ProfileAvatar fullName={t.full_name} photoUrl={t.photo_url} size="sm" /><div className="min-w-0"><p className="text-xs font-semibold text-blue-700">{t.trainer_code}</p><button onClick={() => void openDetails(t.id)} className="text-left font-semibold text-slate-900 hover:text-blue-700">{t.full_name}</button><p className="mt-1 text-xs text-slate-500">{t.email || "No email"}</p></div></div></td>
              <td className="px-5 py-4 text-slate-600">{titleCase(t.trainer_type)}</td>
              <td className="px-5 py-4 text-slate-600">{t.skills?.find((skill) => skill.technical_domain)?.technical_domain || t.qualification || "—"}</td>
              <td className="px-5 py-4 text-slate-600">{t.skills?.length ? t.skills.map((skill) => skill.skill_name).join(", ") : "—"}</td>
              <td className="px-5 py-4 text-slate-600">{t.experience_years} years</td>
              <td className="px-5 py-4 text-slate-600">{[t.city, t.state, t.country].filter(Boolean).join(", ") || "—"}</td>
              <td className="px-5 py-4 text-slate-600">{t.availability?.some((slot) => slot.is_available) ? "Available" : t.availability?.length ? "Unavailable" : "Not recorded"}</td>
              <td className="px-5 py-4 text-slate-600">{t.user_id ? "Linked" : "Not linked"}</td>
              <td className="px-5 py-4"><Badge status={t.lifecycle_status} /></td>
              <td className="px-5 py-4"><div className="flex justify-end gap-3">{canManage && <><button onClick={() => openEdit(t)} className="font-medium text-blue-600 hover:text-blue-800">Edit</button>{t.lifecycle_status !== "ARCHIVED" && <button onClick={() => void changeStatus(t)} className={`font-medium ${t.is_active ? "text-red-600" : "text-emerald-600"}`}>{t.is_active ? "Deactivate" : "Activate"}</button>}<button onClick={() => void changeLifecycle(t, t.lifecycle_status === "ARCHIVED" ? "ACTIVE" : "ARCHIVED")} className={`font-medium ${t.lifecycle_status === "ARCHIVED" ? "text-emerald-600" : "text-slate-600"}`}>{t.lifecycle_status === "ARCHIVED" ? "Restore" : "Archive"}</button></>}</div></td>
            </tr>)}</tbody>
          </table></div>}
        {!loading && total > PAGE_SIZE && <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3 text-sm text-slate-600"><span>Page {page + 1} of {Math.ceil(total / PAGE_SIZE)}</span><div className="flex gap-2"><button disabled={page === 0} onClick={() => { setLoading(true); setPage((current) => current - 1); }} className="rounded border border-slate-300 px-3 py-1.5 disabled:opacity-40">Previous</button><button disabled={(page + 1) * PAGE_SIZE >= total} onClick={() => { setLoading(true); setPage((current) => current + 1); }} className="rounded border border-slate-300 px-3 py-1.5 disabled:opacity-40">Next</button></div></div>}
      </section>

      {showForm && <Modal title={editing ? "Edit trainer profile" : "Add trainer"} onClose={() => setShowForm(false)}>
        <form onSubmit={submitTrainer} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name *"><input required minLength={2} maxLength={150} className={inputClass} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
            <Field label="Trainer type *"><select className={inputClass} value={form.trainer_type} onChange={(e) => {
              const trainerType = e.target.value as TrainerType;
              setForm((current) => ({ ...current, trainer_type: trainerType }));
            }}><option value="INTERNAL">Internal</option><option value="EXTERNAL">External</option><option value="FREELANCE">Freelance</option></select></Field>
            <Field label="Email"><input type="email" className={inputClass} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="Primary contact number"><input type="tel" minLength={7} maxLength={20} className={inputClass} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
            <Field label="Alternate contact number"><input type="tel" minLength={7} maxLength={20} className={inputClass} value={form.alternate_phone} onChange={(e) => setForm({ ...form, alternate_phone: e.target.value })} /></Field>
            <Field label="City"><input maxLength={100} className={inputClass} value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} /></Field>
            <Field label="State"><input maxLength={100} className={inputClass} value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} /></Field>
            <Field label="Country"><input maxLength={100} className={inputClass} value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} /></Field>
            <Field label="Current organisation"><input maxLength={200} className={inputClass} value={form.organisation} onChange={(e) => setForm({ ...form, organisation: e.target.value })} /></Field>
            <Field label="Designation"><input maxLength={150} className={inputClass} value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} /></Field>
            <Field label="Qualification"><input maxLength={255} className={inputClass} value={form.qualification} onChange={(e) => setForm({ ...form, qualification: e.target.value })} /></Field>
            <Field label="Experience (years)"><input type="number" min="0" step="1" className={inputClass} value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: e.target.value })} /></Field>
            <Field label="Linked CRM Trainer Account (optional)">
                <select
                  className={inputClass}
                  value={form.user_id}
                  onChange={(e) => setForm((current) => ({ ...current, user_id: e.target.value }))}
                  disabled={usersLoading || (!editing && createLinkedUser)}
                >
                  <option value="">{usersLoading ? "Loading eligible trainer accounts..." : "No linked account"}</option>
                  {availableUsers.map((user) => (
                    <option key={user.id} value={user.id}>
                      {user.full_name} — {user.email} (ID: {user.id})
                    </option>
                  ))}
                </select>
                {!usersLoading && availableUsers.length === 0 && (
                  <p className="mt-1 text-xs text-slate-500">No unlinked active TRAINER accounts are available. An account can be linked later.</p>
                )}
              </Field>
            {!editing && userRole === "ADMIN" && (
              <div className="sm:col-span-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
                <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
                  <input type="checkbox" checked={createLinkedUser} onChange={(e) => {
                    setCreateLinkedUser(e.target.checked);
                    if (e.target.checked) setForm((current) => ({ ...current, user_id: "" }));
                  }} />
                  Create a new CRM TRAINER account
                </label>
                {createLinkedUser && <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <Field label="Temporary password *"><input required minLength={8} maxLength={128} type="password" autoComplete="new-password" className={inputClass} value={linkedUserPassword} onChange={(e) => setLinkedUserPassword(e.target.value)} /></Field>
                  <Field label="Confirm password *"><input required minLength={8} maxLength={128} type="password" autoComplete="new-password" className={inputClass} value={linkedUserPasswordConfirmation} onChange={(e) => setLinkedUserPasswordConfirmation(e.target.value)} /></Field>
                  <p className="text-xs text-slate-500 sm:col-span-2">The account uses the trainer's email and is assigned the TRAINER role. The user should change this password after first login.</p>
                </div>}
              </div>
            )}
          </div>
          <Field label="Complete address"><textarea rows={3} maxLength={5000} className={inputClass} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
          <Field label="Professional summary"><textarea rows={3} maxLength={10000} className={inputClass} value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} /></Field>
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setShowForm(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700">Cancel</button><button disabled={saving || (!editing && createLinkedUser && (!form.email.trim() || linkedUserPassword !== linkedUserPasswordConfirmation))} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">{saving ? "Saving…" : editing ? "Save changes" : "Create trainer"}</button></div>
        </form>
      </Modal>}

      {selected && <Modal title="Trainer profile" onClose={closeProfile} wide>
        {detailLoading ? <div className="p-8 text-center text-sm text-slate-500">Loading profile…</div> : <>
          {detailError && <div className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{detailError}</div>}
          <div className="flex flex-col justify-between gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-start">
            <div className="flex items-center gap-4"><ProfileAvatar fullName={selected.full_name} photoUrl={selected.photo_url} size="lg" /><div><div className="flex flex-wrap items-center gap-2"><h3 className="text-xl font-bold text-slate-900">{selected.full_name}</h3><Badge status={selected.lifecycle_status} /></div><p className="mt-1 text-sm text-slate-500">{selected.trainer_code} · {titleCase(selected.trainer_type)} · {selected.experience_years} years experience</p><p className="mt-1 text-sm text-slate-600">{selected.email || "No email"}{selected.phone ? ` · ${selected.phone}` : ""}</p></div></div>
            {canManage && <button onClick={() => { closeProfile(); openEdit(selected); }} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">Edit profile</button>}
          </div>
          {canManage && selected.user_id == null && <div className="mt-4"><ProfilePhotoManager fullName={selected.full_name} photoUrl={selected.photo_url} uploadUrl={`/profile-photos/trainers/${selected.id}`} deleteUrl={`/profile-photos/trainers/${selected.id}`} onChanged={async () => { await openDetails(selected.id); await fetchTrainers(); }} /></div>}
          <div className="grid gap-4 py-4 sm:grid-cols-2">
            <Info label="Primary contact number" value={selected.phone || "Not provided"} />
            <Info label="Alternate contact number" value={selected.alternate_phone || "Not provided"} />
            <Info label="City" value={selected.city || "Not provided"} />
            <Info label="State" value={selected.state || "Not provided"} />
            <Info label="Country" value={selected.country || "Not provided"} />
            <Info label="Current organisation" value={selected.organisation || "Not provided"} />
            <Info label="Designation" value={selected.designation || "Not provided"} />
            <Info label="Qualification" value={selected.qualification || "Not provided"} />
            <Info label="Complete address" value={selected.address || "Not provided"} />
            {!isTrainerSelfService && <Info label="Linked CRM user" value={selected.user_id == null ? "Not linked" : `${selected.linked_user_name || "Unknown user"} · ${selected.linked_user_email || "No email"} · ${selected.linked_user_role || "Unknown role"} · ${selected.linked_user_is_active === false ? "Inactive" : "Active"}`} />}
            <Info label="Created" value={formatDate(selected.created_at)} />
            <Info label="Professional summary" value={selected.bio || "Not provided"} />
          </div>
          <section className="border-t border-slate-100 py-5">
            <h4 className="font-semibold text-slate-900">Documents</h4>
            {canUploadDocuments && <form onSubmit={uploadDocument} className="mt-3 grid gap-2 sm:grid-cols-[1fr_2fr_auto]">
              <select aria-label="Document category" className={inputClass + " mt-0"} value={documentType} onChange={(e) => setDocumentType(e.target.value as TrainerDocumentType)}>
                {documentTypes.map((type) => <option key={type} value={type}>{titleCase(type)}</option>)}
              </select>
              <input ref={documentInput} aria-label="Choose trainer document" type="file" accept=".pdf,.doc,.docx,.rtf,.png,.jpg,.jpeg" className={inputClass + " mt-0"} onChange={(e) => setDocumentFile(e.target.files?.[0] || null)} />
              <button disabled={documentSaving || !documentFile} className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">{documentSaving ? "Uploading…" : "Upload"}</button>
              <p className="text-xs text-slate-500 sm:col-span-3">PDF, Word, RTF, PNG or JPEG; maximum file size 10 MB.</p>
            </form>}
            <div className="mt-3 space-y-2">
              {documentsLoading ? <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">Loading documents…</p> :
                documents.length ? documents.map((document) => <div key={document.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2">
                  <div><p className="text-sm font-medium text-slate-800">{document.original_filename}</p><p className="text-xs text-slate-500">{titleCase(document.document_type)} · {document.file_format} · {(document.file_size / 1024).toFixed(1)} KB · {formatDate(document.uploaded_at)}</p></div>
                  <div className="flex gap-3"><button disabled={documentActionId === document.id} onClick={() => void downloadDocument(document)} className="text-xs font-medium text-blue-600 hover:text-blue-800 disabled:opacity-50">{documentActionId === document.id ? "Working…" : "Download"}</button>{canManage && <button disabled={documentActionId === document.id} onClick={() => void removeDocument(document)} className="text-xs font-medium text-red-600 hover:text-red-800 disabled:opacity-50">Delete</button>}</div>
                </div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No documents uploaded yet.</p>}
            </div>
          </section>
          <section className="border-t border-slate-100 py-5">
            <h4 className="font-semibold text-slate-900">Qualifications &amp; certifications</h4>
            {canManage && <form onSubmit={saveQualification} className="mt-3 grid gap-2 sm:grid-cols-2">
              <select aria-label="Record type" className={inputClass + " mt-0"} value={qualificationType} onChange={(e) => setQualificationType(e.target.value as QualificationType)}><option value="QUALIFICATION">Qualification</option><option value="CERTIFICATION">Certification</option></select>
              <input required minLength={2} maxLength={255} className={inputClass + " mt-0"} placeholder="Title" value={qualificationTitle} onChange={(e) => setQualificationTitle(e.target.value)} />
              <input maxLength={255} className={inputClass + " mt-0"} placeholder="Issuing organisation" value={qualificationOrganisation} onChange={(e) => setQualificationOrganisation(e.target.value)} />
              <input maxLength={150} className={inputClass + " mt-0"} placeholder="Credential number" value={qualificationCredential} onChange={(e) => setQualificationCredential(e.target.value)} />
              <Field label="Issued on"><input type="date" className={inputClass} value={qualificationIssuedOn} onChange={(e) => setQualificationIssuedOn(e.target.value)} /></Field>
              <Field label="Expires on"><input type="date" className={inputClass} value={qualificationExpiresOn} onChange={(e) => setQualificationExpiresOn(e.target.value)} /></Field>
              <textarea rows={2} maxLength={10000} className={inputClass + " mt-0 sm:col-span-2"} placeholder="Notes" value={qualificationNotes} onChange={(e) => setQualificationNotes(e.target.value)} />
              <div className="flex gap-2 sm:col-span-2"><button disabled={savingChild || !selected.is_active || Boolean(qualificationIssuedOn && qualificationExpiresOn && qualificationExpiresOn < qualificationIssuedOn)} className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">{editingQualification ? "Save record" : "Add record"}</button>{editingQualification && <button type="button" onClick={cancelQualificationEdit} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700">Cancel</button>}</div>
            </form>}
            <div className="mt-3 space-y-2">{qualifications.length ? qualifications.map((record) => <div key={record.id} className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-slate-200 px-3 py-2"><div><p className="text-sm font-medium text-slate-800">{record.title}</p><p className="text-xs text-slate-500">{titleCase(record.record_type)}{record.issuing_organisation ? ` · ${record.issuing_organisation}` : ""}{record.credential_number ? ` · ${record.credential_number}` : ""}</p>{record.issued_on && <p className="mt-1 text-xs text-slate-500">Issued {formatDate(record.issued_on)}{record.expires_on ? ` · Expires ${formatDate(record.expires_on)}` : ""}</p>}</div>{canManage && <div className="flex gap-3"><button disabled={!selected.is_active} onClick={() => editQualification(record)} className="text-xs font-medium text-blue-600 disabled:opacity-40">Edit</button><button onClick={() => void removeQualification(record)} className="text-xs font-medium text-red-600">Delete</button></div>}</div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No qualifications or certifications recorded.</p>}</div>
          </section>
          <div className="grid gap-6 border-t border-slate-100 pt-5 lg:grid-cols-2">
            <div><h4 className="font-semibold text-slate-900">Skills &amp; proficiency</h4>
              {canManage && <form onSubmit={addSkill} className="mt-3 grid gap-2 sm:grid-cols-2"><input required minLength={2} maxLength={150} className={inputClass + " mt-0"} placeholder="e.g. Python, AI, Robotics" value={skillName} onChange={(e) => setSkillName(e.target.value)} /><input minLength={2} maxLength={150} className={inputClass + " mt-0"} placeholder="Technical domain" value={skillDomain} onChange={(e) => setSkillDomain(e.target.value)} /><select className={inputClass + " mt-0"} value={skillLevel} onChange={(e) => setSkillLevel(e.target.value as Proficiency | "")}><option value="">Not specified</option><option value="BEGINNER">Beginner</option><option value="INTERMEDIATE">Intermediate</option><option value="ADVANCED">Advanced</option><option value="EXPERT">Expert</option></select><div className="flex gap-2"><button disabled={savingChild || !selected.is_active} className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">{editingSkill ? "Save skill" : "Add"}</button>{editingSkill && <button type="button" onClick={cancelSkillEdit} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700">Cancel</button>}</div></form>}
              <div className="mt-3 space-y-2">{skills.length ? skills.map((s) => <div key={s.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2"><div><p className="text-sm font-medium text-slate-800">{s.skill_name}</p><p className="text-xs text-slate-500">{s.technical_domain ? `${s.technical_domain} · ` : ""}{s.proficiency_level ? titleCase(s.proficiency_level) : "Level not specified"}</p></div>{canManage && <div className="flex gap-3"><button disabled={!selected.is_active} onClick={() => editSkill(s)} className="text-xs font-medium text-blue-600 disabled:opacity-40">Edit</button><button onClick={() => void removeSkill(s)} className="text-xs font-medium text-red-600">Remove</button></div>}</div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No skills added yet.</p>}</div>
            </div>
            <div><h4 className="font-semibold text-slate-900">Weekly availability</h4>
              {canManage && <form onSubmit={addAvailability} className="mt-3 grid grid-cols-2 gap-2"><select className={inputClass + " mt-0 col-span-2"} value={slotDay} onChange={(e) => setSlotDay(e.target.value as Day)}>{days.map((d) => <option key={d} value={d}>{titleCase(d)}</option>)}</select><Field label="From"><input required type="time" className={inputClass} value={slotStart} onChange={(e) => setSlotStart(e.target.value)} /></Field><Field label="To"><input required type="time" className={inputClass} value={slotEnd} onChange={(e) => setSlotEnd(e.target.value)} /></Field><label className="col-span-2 flex items-center gap-2 text-sm text-slate-600"><input type="checkbox" checked={slotAvailable} onChange={(e) => setSlotAvailable(e.target.checked)} /> Available during this slot</label><button disabled={savingChild || !selected.is_active || slotStart >= slotEnd} className="col-span-2 rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">{editingAvailability ? "Save availability" : "Add availability"}</button>{editingAvailability && <button type="button" onClick={cancelAvailabilityEdit} className="col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700">Cancel edit</button>}</form>}
              <div className="mt-3 space-y-2">{availability.length ? availability.map((a) => <div key={a.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2"><div><p className="text-sm font-medium text-slate-800">{titleCase(a.day_of_week)} · {a.start_time.slice(0,5)}–{a.end_time.slice(0,5)}</p><p className="text-xs text-slate-500">{a.is_available ? "Available" : "Unavailable"}</p></div>{canManage && <div className="flex gap-3"><button disabled={!selected.is_active} onClick={() => editAvailability(a)} className="text-xs font-medium text-blue-600 disabled:opacity-40">Edit</button><button onClick={() => void removeAvailability(a)} className="text-xs font-medium text-red-600">Delete</button></div>}</div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No availability recorded.</p>}</div>
            </div>
          </div>
          <section className="border-t border-slate-100 py-5">
            <h4 className="font-semibold text-slate-900">Training assignments / history</h4>
            <div className="mt-3 space-y-2">{assignments.length ? assignments.map((assignment) => <div key={assignment.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 px-3 py-2"><div><p className="text-sm font-medium text-slate-800">{assignment.assignment_title}</p><p className="text-xs text-slate-500">Program #{assignment.training_program_id} · {formatDate(assignment.start_date)}{assignment.end_date ? ` – ${formatDate(assignment.end_date)}` : ""}</p></div><span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">{titleCase(assignment.assignment_status)}</span></div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No training assignments have been recorded yet.</p>}</div>
          </section>
          <RecordDocumentsPanel module="TRAINER" recordId={selected.id} recordName={selected.full_name} />
          <section className="border-t border-slate-100 py-5">
            <h4 className="font-semibold text-slate-900">Activity history</h4>
            <div className="mt-3 space-y-2">{activity.length ? activity.map((item) => <div key={item.id} className="rounded-lg border border-slate-200 px-3 py-2"><div className="flex items-center justify-between gap-3"><p className="text-sm font-medium text-slate-800">{titleCase(item.action)}</p><p className="text-xs text-slate-500">{formatDate(item.created_at)}</p></div>{item.description && <p className="mt-1 text-xs text-slate-500">{item.description}</p>}</div>) : <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No trainer activity has been recorded yet.</p>}</div>
          </section>
        </>}
      </Modal>}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold text-slate-900">{value}</p></div>;
}
function Badge({ status }: { status: "ACTIVE" | "INACTIVE" | "ARCHIVED" }) {
  const styles = status === "ACTIVE" ? "bg-emerald-50 text-emerald-700" : status === "ARCHIVED" ? "bg-amber-50 text-amber-700" : "bg-slate-100 text-slate-600";
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${styles}`}>{titleCase(status)}</span>;
}
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className={labelClass}>{label}{children}</label>;
}
function Info({ label, value }: { label: string; value: string }) {
  return <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{label}</p><p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">{value}</p></div>;
}
function Modal({ title, children, onClose, wide = false }: { title: string; children: React.ReactNode; onClose: () => void; wide?: boolean }) {
  const titleId = useId();
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-3 sm:p-6" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      className={`max-h-[92vh] w-full overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl sm:p-6 ${wide ? "max-w-5xl" : "max-w-2xl"}`}
    >
      <div className="mb-5 flex items-center justify-between"><h2 id={titleId} className="text-lg font-bold text-slate-900">{title}</h2><button type="button" onClick={onClose} aria-label="Close" className="rounded-lg px-2 py-1 text-2xl leading-none text-slate-400 hover:bg-slate-100">×</button></div>
      {children}
    </div>
  </div>;
}
