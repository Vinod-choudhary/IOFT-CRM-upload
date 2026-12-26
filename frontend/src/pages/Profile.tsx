import { useEffect, useState } from "react";
import {
  FileText,
  GraduationCap,
  Hash,
  Mail,
  MapPin,
  Shield,
  User,
  Plus,
  Pencil,
  Trash2,
  Save,
  X,
  Upload,
} from "lucide-react";

import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";
import { useAuth } from "../context/AuthContext";
import ProfileAvatar from "../components/common/ProfileAvatar";
import ProfilePhotoManager from "../components/common/ProfilePhotoManager";

type DocumentType =
  | "RESUME"
  | "QUALIFICATION_CERTIFICATE"
  | "PROFESSIONAL_CERTIFICATION"
  | "OTHER";

interface TrainerProfile {
  id: number;
  trainer_code: string;
  full_name: string;
  photo_url?: string | null;
  email?: string | null;
  phone?: string | null;
  alternate_phone?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  address?: string | null;
  organisation?: string | null;
  designation?: string | null;
  specialisation?: string | null;
  trainer_type: string;
  qualification?: string | null;
  experience_years: number;
  bio?: string | null;
  is_active: boolean;
  lifecycle_status: "ACTIVE" | "INACTIVE" | "ARCHIVED";
  created_by_name?: string | null;
  created_at: string;
  updated_at: string;
}

interface TrainerSkill {
  id: number;
  skill_name: string;
  technical_domain?: string | null;
  proficiency_level?: string | null;
}

interface TrainerAvailability {
  id: number;
  day_of_week: string;
  start_time: string;
  end_time: string;
  is_available: boolean;
  availability_status?: string;
  preferred_location?: string | null;
  willing_to_travel?: boolean;
  available_regions?: string[];
}

interface TrainerQualification {
  id: number;
  trainer_id: number;
  record_type: "QUALIFICATION" | "CERTIFICATION";
  title: string;
  issuing_organisation?: string | null;
  credential_number?: string | null;
  issued_on?: string | null;
  expires_on?: string | null;
  notes?: string | null;
  supporting_document_id?: number | null;
}

interface TrainerDocument {
  id: number;
  document_type: DocumentType;
  original_filename: string;
  file_format: string;
  file_size: number;
  uploaded_at: string;
}

interface TrainerAssignment {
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
  created_at: string;
}

const DAYS = [
  "MONDAY",
  "TUESDAY",
  "WEDNESDAY",
  "THURSDAY",
  "FRIDAY",
  "SATURDAY",
  "SUNDAY",
];

const PROFICIENCY = [
  "BEGINNER",
  "INTERMEDIATE",
  "ADVANCED",
  "EXPERT",
];

const DOMAINS = [
  "Web Development",
  "App Development",
  "Artificial Intelligence",
  "Machine Learning",
  "Deep Learning",
  "Generative AI",
  "Agentic AI",
  "Data Science",
  "Robotics",
  "Internet of Things",
  "AR/VR",
  "Mixed Reality",
  "Computer Vision",
  "Cybersecurity",
  "Cloud Computing",
  "Other",
];

const DOCUMENT_TYPES: DocumentType[] = [
  "RESUME",
  "QUALIFICATION_CERTIFICATE",
  "PROFESSIONAL_CERTIFICATION",
  "OTHER",
];

const inputClass =
  "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100";

const buttonClass =
  "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50";

function titleCase(value: string) {
  return value
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatDate(value?: string | null) {
  if (!value) return "Not provided";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString(undefined, {
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
}

function EmptyState({ message }: { message: string }) {
  return (
    <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
      {message}
    </p>
  );
}

function Section({
  title,
  children,
  action,
}: {
  title: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <section className="mt-8 border-t border-slate-100 pt-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-base font-semibold text-slate-800">
          {title}
        </h3>
        {action}
      </div>
      {children}
    </section>
  );
}

function Field({
  label,
  value,
  onChange,
  type = "text",
  required = false,
  disabled = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  required?: boolean;
  disabled?: boolean;
}) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <input
        type={type}
        required={required}
        disabled={disabled}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={inputClass}
      />
    </label>
  );
}

export default function Profile() {
  const { user, refreshUser } = useAuth();

  const [trainer, setTrainer] = useState<TrainerProfile | null>(null);
  const [skills, setSkills] = useState<TrainerSkill[]>([]);
  const [availability, setAvailability] = useState<TrainerAvailability[]>([]);
  const [qualifications, setQualifications] = useState<TrainerQualification[]>([]);
  const [documents, setDocuments] = useState<TrainerDocument[]>([]);
  const [assignments, setAssignments] = useState<TrainerAssignment[]>([]);
  const [activity, setActivity] = useState<TrainerActivity[]>([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [editingProfile, setEditingProfile] = useState(false);
  const [editingSkill, setEditingSkill] = useState<number | null>(null);
  const [editingQualification, setEditingQualification] = useState<number | null>(null);
  const [editingAvailability, setEditingAvailability] = useState<number | null>(null);

  const [skillForm, setSkillForm] = useState({
    skill_name: "",
    technical_domain: "",
    proficiency_level: "INTERMEDIATE",
  });

  const [qualificationForm, setQualificationForm] = useState({
    record_type: "QUALIFICATION",
    title: "",
    issuing_organisation: "",
    credential_number: "",
    issued_on: "",
    expires_on: "",
    notes: "",
  });

  const [availabilityForm, setAvailabilityForm] = useState({
    day_of_week: "MONDAY",
    start_time: "09:00",
    end_time: "17:00",
    availability_status: "AVAILABLE",
    preferred_location: "",
    willing_to_travel: false,
    available_regions: "",
  });

  const [documentType, setDocumentType] =
    useState<DocumentType>("RESUME");

  const [documentFile, setDocumentFile] = useState<File | null>(null);
  const [documentBusy, setDocumentBusy] = useState(false);

  const [profileForm, setProfileForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    alternate_phone: "",
    city: "",
    state: "",
    country: "",
    address: "",
    organisation: "",
    designation: "",
    specialisation: "",
    trainer_type: "INTERNAL",
    qualification: "",
    experience_years: "0",
    bio: "",
  });

  // Common personal profile fields are stored on the authenticated CRM user.
  const [editingPersonalProfile, setEditingPersonalProfile] = useState(false);
  const [personalForm, setPersonalForm] = useState({
    full_name: user?.full_name || "",
    phone: user?.phone || "",
    alternate_phone: user?.alternate_phone || "",
    city: user?.city || "",
    state: user?.state || "",
    country: user?.country || "",
    address: user?.address || "",
  });
  const [personalDisplay, setPersonalDisplay] = useState({
    full_name: user?.full_name || "",
    phone: user?.phone || "",
    alternate_phone: user?.alternate_phone || "",
    city: user?.city || "",
    state: user?.state || "",
    country: user?.country || "",
    address: user?.address || "",
  });

  const isTrainer =
    (user?.role || "").trim().toUpperCase().replace(/[\s-]+/g, "_") ===
    "TRAINER";

  const userFullName = user?.full_name || "";

useEffect(() => {
  if (!userFullName) return;

  const timer = window.setTimeout(() => {
    setPersonalForm((current) => ({
      ...current,
      full_name: userFullName || current.full_name,
    }));

    setPersonalDisplay((current) => ({
      ...current,
      full_name: userFullName || current.full_name,
    }));
  }, 0);

  return () => window.clearTimeout(timer);
}, [userFullName]);

  function cancelPersonalEdit() {
    setPersonalForm(personalDisplay);
    setEditingPersonalProfile(false);
    setError("");
  }

  async function savePersonalProfile() {
    if (!personalForm.full_name.trim()) {
      setError("Full name is required.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const response = await api.patch("/auth/me", {
        ...personalForm,
        full_name: personalForm.full_name.trim(),
      });
      const saved = response.data;
      const nextProfile = {
        full_name: saved.full_name || "",
        phone: saved.phone || "",
        alternate_phone: saved.alternate_phone || "",
        city: saved.city || "",
        state: saved.state || "",
        country: saved.country || "",
        address: saved.address || "",
      };
      setPersonalDisplay(nextProfile);
      setPersonalForm(nextProfile);
      await refreshUser();
      setEditingPersonalProfile(false);
      showSuccess("Your personal profile has been saved successfully.");
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, "Your profile could not be saved."));
    } finally {
      setSaving(false);
    }
  }

  async function loadProfile() {
    setLoading(true);
    setError("");

    try {
      const userResponse = await api.get<{
        full_name: string; phone?: string | null; alternate_phone?: string | null;
        city?: string | null; state?: string | null; country?: string | null; address?: string | null;
      }>("/auth/me");
      const account = userResponse.data;
      const commonProfile = {
        full_name: account.full_name || "",
        phone: account.phone || "",
        alternate_phone: account.alternate_phone || "",
        city: account.city || "",
        state: account.state || "",
        country: account.country || "",
        address: account.address || "",
      };
      setPersonalDisplay(commonProfile);
      setPersonalForm(commonProfile);

      if (!isTrainer) {
        setTrainer(null);
        setLoading(false);
        return;
      }

      const profileResponse = await api.get<TrainerProfile>("/trainers/me");
      const profile = profileResponse.data;
      setTrainer(profile);

      setProfileForm({
        full_name: profile.full_name || "",
        email: profile.email || "",
        phone: profile.phone || "",
        alternate_phone: profile.alternate_phone || "",
        city: profile.city || "",
        state: profile.state || "",
        country: profile.country || "",
        address: profile.address || "",
        organisation: profile.organisation || "",
        designation: profile.designation || "",
        specialisation: profile.specialisation || "",
        trainer_type: profile.trainer_type || "INTERNAL",
        qualification: profile.qualification || "",
        experience_years: String(profile.experience_years ?? 0),
        bio: profile.bio || "",
      });

      const results = await Promise.allSettled([
        api.get<{ skills: TrainerSkill[] }>("/trainers/me/skills/"),
        api.get<{ availability: TrainerAvailability[] }>(
          "/trainers/me/availability/",
        ),
        api.get<TrainerQualification[]>("/trainers/me/qualifications"),
        api.get<TrainerDocument[]>("/trainers/me/documents"),
        api.get<{ assignments: TrainerAssignment[] }>(
          "/trainers/me/assignments",
        ),
        api.get<{ records: TrainerActivity[] }>(
          "/trainers/me/activity",
        ),
      ]);

      const [
        skillResult,
        availabilityResult,
        qualificationResult,
        documentResult,
        assignmentResult,
        activityResult,
      ] = results;

      if (skillResult.status === "fulfilled") {
        setSkills(skillResult.value.data.skills || []);
      }

      if (availabilityResult.status === "fulfilled") {
        setAvailability(
          availabilityResult.value.data.availability || [],
        );
      }

      if (qualificationResult.status === "fulfilled") {
        setQualifications(qualificationResult.value.data || []);
      }

      if (documentResult.status === "fulfilled") {
        setDocuments(documentResult.value.data || []);
      }

      if (assignmentResult.status === "fulfilled") {
        setAssignments(
          assignmentResult.value.data.assignments || [],
        );
      }

      if (activityResult.status === "fulfilled") {
        setActivity(activityResult.value.data.records || []);
      }

      const failedRequests = results.filter(
        (result) => result.status === "rejected",
      );

      if (failedRequests.length) {
        setError(
          "Some profile sections could not be loaded. Please refresh and try again.",
        );
      }
    } catch (requestError: unknown) {
      setError(
        getApiErrorMessage(
          requestError,
          "Your profile could not be loaded.",
        ),
      );
    } finally {
      setLoading(false);
    }
  }

useEffect(() => {
  const timer = window.setTimeout(() => {
    void loadProfile();
  }, 0);

  return () => window.clearTimeout(timer);

  // loadProfile is intentionally invoked when the authenticated role changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
}, [user?.role]);

  function showSuccess(message: string) {
    setSuccess(message);
    setError("");

    window.setTimeout(() => {
      setSuccess("");
    }, 4000);
  }

  async function performAction(
    action: () => Promise<unknown>,
    successMessage: string,
  ) {
    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await action();
      await loadProfile();
      showSuccess(successMessage);
    } catch (requestError: unknown) {
      setError(
        getApiErrorMessage(requestError, "The operation could not be completed."),
      );
    } finally {
      setSaving(false);
    }
  }

  async function saveProfile() {
    await performAction(
      () =>
        api.put("/trainers/me", {
          ...profileForm,
          experience_years: Number(profileForm.experience_years),
        }),
      "Trainer profile updated successfully.",
    );

    setEditingProfile(false);
  }

  async function saveSkill() {
    if (!trainer || !skillForm.skill_name.trim()) {
      setError("Please enter a skill name.");
      return;
    }

    const payload = {
      skill_name: skillForm.skill_name.trim(),
      technical_domain: skillForm.technical_domain || null,
      proficiency_level: skillForm.proficiency_level,
    };

    await performAction(
      () =>
        editingSkill
          ? api.put(`/trainers/me/skills/${editingSkill}`, payload)
          : api.post("/trainers/me/skills/", {
              ...payload,
              trainer_id: trainer.id,
            }),
      editingSkill ? "Skill updated." : "Skill added.",
    );

    setEditingSkill(null);
    setSkillForm({
      skill_name: "",
      technical_domain: "",
      proficiency_level: "INTERMEDIATE",
    });
  }

  async function deleteSkill(id: number) {
    if (!window.confirm("Delete this skill?")) return;

    await performAction(
      () => api.delete(`/trainers/me/skills/${id}`),
      "Skill deleted.",
    );
  }

  async function saveQualification() {
    if (!trainer || !qualificationForm.title.trim()) {
      setError("Please enter a qualification or certification title.");
      return;
    }

    if (
      qualificationForm.issued_on &&
      qualificationForm.expires_on &&
      qualificationForm.expires_on < qualificationForm.issued_on
    ) {
      setError("Expiry date cannot be earlier than issue date.");
      return;
    }

    const payload = {
      record_type: qualificationForm.record_type,
      title: qualificationForm.title.trim(),
      issuing_organisation:
        qualificationForm.issuing_organisation || null,
      credential_number: qualificationForm.credential_number || null,
      issued_on: qualificationForm.issued_on || null,
      expires_on: qualificationForm.expires_on || null,
      notes: qualificationForm.notes || null,
    };

    await performAction(
      () =>
        editingQualification
          ? api.put(
              `/trainers/me/qualifications/${editingQualification}`,
              payload,
            )
          : api.post("/trainers/me/qualifications", {
              ...payload,
              trainer_id: trainer.id,
            }),
      editingQualification
        ? "Qualification updated."
        : "Qualification added.",
    );

    setEditingQualification(null);

    setQualificationForm({
      record_type: "QUALIFICATION",
      title: "",
      issuing_organisation: "",
      credential_number: "",
      issued_on: "",
      expires_on: "",
      notes: "",
    });
  }

  async function deleteQualification(id: number) {
    if (!window.confirm("Delete this qualification or certification?")) return;

    await performAction(
      () => api.delete(`/trainers/me/qualifications/${id}`),
      "Qualification deleted.",
    );
  }

  async function saveAvailability() {
    if (!trainer) return;

    if (availabilityForm.start_time >= availabilityForm.end_time) {
      setError("End time must be later than start time.");
      return;
    }

    const status = availabilityForm.availability_status;

    const payload = {
      day_of_week: availabilityForm.day_of_week,
      start_time: availabilityForm.start_time,
      end_time: availabilityForm.end_time,
      availability_status: status,
      is_available: status !== "UNAVAILABLE",
      preferred_location: availabilityForm.preferred_location || null,
      willing_to_travel: availabilityForm.willing_to_travel,
      available_regions: availabilityForm.available_regions
        .split(",")
        .map((region) => region.trim())
        .filter(Boolean),
    };

    await performAction(
      () =>
        editingAvailability
          ? api.put(
              `/trainers/me/availability/${editingAvailability}`,
              payload,
            )
          : api.post("/trainers/me/availability/", {
              ...payload,
              trainer_id: trainer.id,
            }),
      editingAvailability
        ? "Availability updated."
        : "Availability added.",
    );

    setEditingAvailability(null);

    setAvailabilityForm({
      day_of_week: "MONDAY",
      start_time: "09:00",
      end_time: "17:00",
      availability_status: "AVAILABLE",
      preferred_location: "",
      willing_to_travel: false,
      available_regions: "",
    });
  }

  async function deleteAvailability(id: number) {
    if (!window.confirm("Delete this availability slot?")) return;

    await performAction(
      () => api.delete(`/trainers/me/availability/${id}`),
      "Availability deleted.",
    );
  }

  async function uploadDocument() {
    if (!documentFile) {
      setError("Please select a document.");
      return;
    }

    if (documentFile.size > 10 * 1024 * 1024) {
      setError("Document size cannot exceed 10 MB.");
      return;
    }

    const allowedExtensions = [
      "doc",
      "docx",
      "jpeg",
      "jpg",
      "pdf",
      "png",
      "rtf",
    ];

    const extension = documentFile.name.split(".").pop()?.toLowerCase();

    if (!extension || !allowedExtensions.includes(extension)) {
      setError("Unsupported document format.");
      return;
    }

    setDocumentBusy(true);
    setError("");

    try {
      await api.post(
        "/trainers/me/documents",
        documentFile,
        {
          params: {
            document_type: documentType,
            filename: documentFile.name,
          },
          headers: {
            "Content-Type": "application/octet-stream",
          },
        },
      );

      setDocumentFile(null);

      const fileInput = window.document.getElementById(
        "trainer-document-input",
      ) as HTMLInputElement | null;

      if (fileInput) fileInput.value = "";

      await loadProfile();
      showSuccess("Document uploaded successfully.");
    } catch (requestError: unknown) {
      setError(
        getApiErrorMessage(
          requestError,
          "Document upload failed.",
        ),
      );
    } finally {
      setDocumentBusy(false);
    }
  }

  async function downloadDocument(document: TrainerDocument) {
    try {
      const response = await api.get(
        `/trainers/me/documents/${document.id}/download`,
        { responseType: "blob" },
      );

      const url = URL.createObjectURL(response.data);
      const anchor = window.document.createElement("a");

      anchor.href = url;
      anchor.download = document.original_filename;
      anchor.click();

      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (requestError: unknown) {
      setError(
        getApiErrorMessage(
          requestError,
          "Document download failed.",
        ),
      );
    }
  }

  function editSkill(skill: TrainerSkill) {
    setEditingSkill(skill.id);

    setSkillForm({
      skill_name: skill.skill_name,
      technical_domain: skill.technical_domain || "",
      proficiency_level: skill.proficiency_level || "INTERMEDIATE",
    });
  }

  function editQualification(record: TrainerQualification) {
    setEditingQualification(record.id);

    setQualificationForm({
      record_type: record.record_type,
      title: record.title,
      issuing_organisation: record.issuing_organisation || "",
      credential_number: record.credential_number || "",
      issued_on: record.issued_on || "",
      expires_on: record.expires_on || "",
      notes: record.notes || "",
    });
  }

  function editAvailability(slot: TrainerAvailability) {
    setEditingAvailability(slot.id);

    setAvailabilityForm({
      day_of_week: slot.day_of_week,
      start_time: slot.start_time.slice(0, 5),
      end_time: slot.end_time.slice(0, 5),
      availability_status:
        slot.availability_status ||
        (slot.is_available ? "AVAILABLE" : "UNAVAILABLE"),
      preferred_location: slot.preferred_location || "",
      willing_to_travel: slot.willing_to_travel || false,
      available_regions: (slot.available_regions || []).join(", "),
    });
  }

  if (!user) {
    return (
      <div className="rounded-xl border bg-white p-6">
        Unable to load profile information.
      </div>
    );
  }

  const accountDetails = [
    { label: "Full Name", value: personalDisplay.full_name, icon: User },
    { label: "Email Address", value: user.email, icon: Mail },
    { label: "Account Role", value: titleCase(user.role), icon: Shield },
    { label: "User ID", value: String(user.id), icon: Hash },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          My Profile
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Manage your CRM account and professional trainer information.
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      {success && (
        <div
          role="status"
          className="rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700"
        >
          {success}
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col items-center gap-4 border-b border-slate-100 pb-6 sm:flex-row">
          <ProfileAvatar
            fullName={trainer?.full_name || personalDisplay.full_name || user.full_name}
            photoUrl={trainer?.photo_url || user.photo_url}
            size="lg"
          />

          <div className="text-center sm:text-left">
            <h2 className="text-xl font-semibold text-slate-900">
              {trainer?.full_name || personalDisplay.full_name || user.full_name}
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              {trainer?.email || user.email}
            </p>

            <span className="mt-2 inline-flex rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
              {titleCase(user.role)}
            </span>
          </div>
        </div>

        <div className="mt-6">
          <ProfilePhotoManager
            fullName={user.full_name}
            photoUrl={user.photo_url}
            uploadUrl="/profile-photos/me"
            deleteUrl="/profile-photos/me"
            onChanged={refreshUser}
          />
        </div>

        <Section
          title="Personal Information"
          action={
            <button
              type="button"
              className={`${buttonClass} ${editingPersonalProfile ? "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50" : "bg-blue-600 text-white hover:bg-blue-700"}`}
              onClick={() => {
                if (editingPersonalProfile) {
                  cancelPersonalEdit();
                } else {
                  setPersonalForm(personalDisplay);
                  setEditingPersonalProfile(true);
                  setError("");
                  setSuccess("");
                }
              }}
            >
              {editingPersonalProfile ? <X size={16} /> : <Pencil size={16} />}
              {editingPersonalProfile ? "Cancel" : "Edit Personal Information"}
            </button>
          }
        >
          {editingPersonalProfile ? (
            <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Full Name"
                  value={personalForm.full_name}
                  onChange={(value) =>
                    setPersonalForm({ ...personalForm, full_name: value })
                  }
                  required
                  disabled={isTrainer}
                />
                <Field
                  label="Phone Number"
                  value={personalForm.phone}
                  onChange={(value) =>
                    setPersonalForm({ ...personalForm, phone: value })
                  }
                  disabled={isTrainer}
                />
                <Field
                  label="Alternate Phone Number"
                  value={personalForm.alternate_phone}
                  onChange={(value) =>
                    setPersonalForm({ ...personalForm, alternate_phone: value })
                  }
                />
                <Field
                  label="City"
                  value={personalForm.city}
                  onChange={(value) =>
                    setPersonalForm({ ...personalForm, city: value })
                  }
                />
                <Field
                  label="State"
                  value={personalForm.state}
                  onChange={(value) =>
                    setPersonalForm({ ...personalForm, state: value })
                  }
                />
                <Field
                  label="Country"
                  value={personalForm.country}
                  onChange={(value) =>
                    setPersonalForm({ ...personalForm, country: value })
                  }
                />
              </div>

              {isTrainer && (
                <p className="text-xs text-amber-700">
                  Trainers must use the identity verification process to change their full name or primary phone number.
                </p>
              )}

              <label className="block text-sm font-medium text-slate-700">
                Complete Address
                <textarea
                  className={inputClass}
                  rows={3}
                  value={personalForm.address}
                  onChange={(event) =>
                    setPersonalForm({ ...personalForm, address: event.target.value })
                  }
                />
              </label>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={savePersonalProfile}
                  disabled={saving}
                  className={`${buttonClass} bg-green-600 text-white hover:bg-green-700`}
                >
                  <Save size={16} />
                  {saving ? "Saving..." : "Save Changes"}
                </button>
                <button
                  type="button"
                  onClick={cancelPersonalEdit}
                  className={`${buttonClass} border border-slate-300 bg-white text-slate-700 hover:bg-slate-50`}
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {[
                ["Phone Number", personalDisplay.phone],
                ["Alternate Phone Number", personalDisplay.alternate_phone],
                ["City", personalDisplay.city],
                ["State", personalDisplay.state],
                ["Country", personalDisplay.country],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg border border-slate-200 p-4">
                  <p className="text-sm text-slate-500">{label}</p>
                  <p className="mt-2 font-medium text-slate-900">{value || "Not provided"}</p>
                </div>
              ))}
              <div className="rounded-lg border border-slate-200 p-4 sm:col-span-2">
                <p className="text-sm text-slate-500">Complete Address</p>
                <p className="mt-2 whitespace-pre-wrap font-medium text-slate-900">
                  {personalDisplay.address || "Not provided"}
                </p>
              </div>
            </div>
          )}
        </Section>

        <Section title="CRM Account Information">
          <div className="grid gap-4 sm:grid-cols-2">
            {accountDetails.map((item) => {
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
        </Section>

        {loading && (
          <p className="mt-6 rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
            Loading trainer information...
          </p>
        )}

        {!loading && !isTrainer && (
          <EmptyState message="Your CRM account information is available above. Trainer-specific information is available to linked trainer accounts." />
        )}

        {!loading && isTrainer && trainer && (
          <>
            <Section
              title="Trainer Professional Profile"
              action={
                <button
                  type="button"
                  className={`${buttonClass} bg-blue-600 text-white hover:bg-blue-700`}
                  onClick={() => setEditingProfile(!editingProfile)}
                >
                  {editingProfile ? <X size={16} /> : <Pencil size={16} />}
                  {editingProfile ? "Cancel" : "Edit Profile"}
                </button>
              }
            >
              {editingProfile ? (
                <div className="space-y-4">
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field
                      label="Full Name"
                      value={profileForm.full_name}
                      onChange={(value) =>
                        setProfileForm({ ...profileForm, full_name: value })
                      }
                      required
                    />

                    <Field
                      label="Email"
                      type="email"
                      value={profileForm.email}
                      onChange={(value) =>
                        setProfileForm({ ...profileForm, email: value })
                      }
                    />

                    <Field
                      label="Phone"
                      value={profileForm.phone}
                      onChange={(value) =>
                        setProfileForm({ ...profileForm, phone: value })
                      }
                    />

                    <Field
                      label="Alternate Phone"
                      value={profileForm.alternate_phone}
                      onChange={(value) =>
                        setProfileForm({
                          ...profileForm,
                          alternate_phone: value,
                        })
                      }
                    />

                    <Field
                      label="Organisation"
                      value={profileForm.organisation}
                      onChange={(value) =>
                        setProfileForm({
                          ...profileForm,
                          organisation: value,
                        })
                      }
                    />

                    <Field
                      label="Designation"
                      value={profileForm.designation}
                      onChange={(value) =>
                        setProfileForm({
                          ...profileForm,
                          designation: value,
                        })
                      }
                    />

                    <Field
                      label="Specialisation"
                      value={profileForm.specialisation}
                      onChange={(value) =>
                        setProfileForm({
                          ...profileForm,
                          specialisation: value,
                        })
                      }
                    />

                    <Field
                      label="Experience (years)"
                      type="number"
                      value={profileForm.experience_years}
                      onChange={(value) =>
                        setProfileForm({
                          ...profileForm,
                          experience_years: value,
                        })
                      }
                    />

                    <Field
                      label="City"
                      value={profileForm.city}
                      onChange={(value) =>
                        setProfileForm({ ...profileForm, city: value })
                      }
                    />

                    <Field
                      label="State"
                      value={profileForm.state}
                      onChange={(value) =>
                        setProfileForm({ ...profileForm, state: value })
                      }
                    />

                    <Field
                      label="Country"
                      value={profileForm.country}
                      onChange={(value) =>
                        setProfileForm({ ...profileForm, country: value })
                      }
                    />

                    <Field
                      label="Highest Qualification"
                      value={profileForm.qualification}
                      onChange={(value) =>
                        setProfileForm({
                          ...profileForm,
                          qualification: value,
                        })
                      }
                    />
                  </div>

                  <label className="block text-sm font-medium text-slate-700">
                    Complete Address
                    <textarea
                      className={inputClass}
                      rows={3}
                      value={profileForm.address}
                      onChange={(event) =>
                        setProfileForm({
                          ...profileForm,
                          address: event.target.value,
                        })
                      }
                    />
                  </label>

                  <label className="block text-sm font-medium text-slate-700">
                    Professional Summary
                    <textarea
                      className={inputClass}
                      rows={4}
                      value={profileForm.bio}
                      onChange={(event) =>
                        setProfileForm({
                          ...profileForm,
                          bio: event.target.value,
                        })
                      }
                    />
                  </label>

                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => void saveProfile()}
                    className={`${buttonClass} bg-green-600 text-white hover:bg-green-700`}
                  >
                    <Save size={16} />
                    {saving ? "Saving..." : "Save Profile"}
                  </button>
                </div>
              ) : (
                <>
                  <div className="grid gap-4 sm:grid-cols-2">
                    {[
                      ["Trainer ID", trainer.trainer_code, Hash],
                      ["Trainer Type", titleCase(trainer.trainer_type), Shield],
                      ["Experience", `${trainer.experience_years} years`, GraduationCap],
                      ["Lifecycle Status", titleCase(trainer.lifecycle_status), Shield],
                      ["Phone", trainer.phone || "Not provided", User],
                      ["Alternate Phone", trainer.alternate_phone || "Not provided", User],
                      [
                        "Location",
                        [trainer.city, trainer.state, trainer.country]
                          .filter(Boolean)
                          .join(", ") || "Not provided",
                        MapPin,
                      ],
                      ["Organisation", trainer.organisation || "Not provided", GraduationCap],
                      ["Designation", trainer.designation || "Not provided", User],
                      ["Specialisation", trainer.specialisation || "Not provided", GraduationCap],
                      ["Highest Qualification", trainer.qualification || "Not provided", GraduationCap],
                      ["Address", trainer.address || "Not provided", MapPin],
                    ].map(([label, value, Icon]) => {
                      const IconComponent = Icon as typeof User;

                      return (
                        <div
                          key={label as string}
                          className="rounded-lg border border-slate-200 p-4"
                        >
                          <div className="flex items-center gap-2 text-sm text-slate-500">
                            <IconComponent size={16} />
                            {label as string}
                          </div>
                          <p className="mt-2 font-medium text-slate-900">
                            {value as string}
                          </p>
                        </div>
                      );
                    })}
                  </div>

                  <div className="mt-4 rounded-lg border border-slate-200 p-4">
                    <p className="text-sm text-slate-500">
                      Professional Summary
                    </p>
                    <p className="mt-2 whitespace-pre-wrap text-sm text-slate-800">
                      {trainer.bio || "Not provided"}
                    </p>
                  </div>
                </>
              )}
            </Section>

            <Section
              title="Skills and Expertise"
              action={
                <button
                  type="button"
                  className={`${buttonClass} bg-blue-600 text-white hover:bg-blue-700`}
                  onClick={() => {
                    setEditingSkill(null);
                    setSkillForm({
                      skill_name: "",
                      technical_domain: "",
                      proficiency_level: "INTERMEDIATE",
                    });
                    setError("");
                  }}
                >
                  <Plus size={16} />
                  Add Skill
                </button>
              }
            >
              <div className="mb-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h4 className="mb-3 font-medium text-slate-800">
                  {editingSkill ? "Edit Skill" : "Add New Skill"}
                </h4>

                <div className="grid gap-3 sm:grid-cols-3">
                  <Field
                    label="Skill Name"
                    value={skillForm.skill_name}
                    onChange={(value) =>
                      setSkillForm({ ...skillForm, skill_name: value })
                    }
                  />

                  <label className="block text-sm font-medium text-slate-700">
                    Technical Domain
                    <select
                      className={inputClass}
                      value={skillForm.technical_domain}
                      onChange={(event) =>
                        setSkillForm({
                          ...skillForm,
                          technical_domain: event.target.value,
                        })
                      }
                    >
                      <option value="">Select Domain</option>
                      {DOMAINS.map((domain) => (
                        <option key={domain} value={domain}>
                          {domain}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="block text-sm font-medium text-slate-700">
                    Proficiency
                    <select
                      className={inputClass}
                      value={skillForm.proficiency_level}
                      onChange={(event) =>
                        setSkillForm({
                          ...skillForm,
                          proficiency_level: event.target.value,
                        })
                      }
                    >
                      {PROFICIENCY.map((level) => (
                        <option key={level} value={level}>
                          {titleCase(level)}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="mt-3 flex gap-2">
                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => void saveSkill()}
                    className={`${buttonClass} bg-green-600 text-white`}
                  >
                    <Save size={16} />
                    Save Skill
                  </button>

                  {editingSkill && (
                    <button
                      type="button"
                      onClick={() => setEditingSkill(null)}
                      className={`${buttonClass} border border-slate-300`}
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </div>

              {skills.length ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  {skills.map((skill) => (
                    <div
                      key={skill.id}
                      className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-4"
                    >
                      <div>
                        <p className="font-medium text-slate-900">
                          {skill.skill_name}
                        </p>
                        <p className="mt-1 text-sm text-slate-500">
                          {skill.technical_domain || "Domain not specified"}
                          {skill.proficiency_level
                            ? ` · ${titleCase(skill.proficiency_level)}`
                            : ""}
                        </p>
                      </div>

                      <div className="flex gap-2">
                        <button
                          type="button"
                          aria-label="Edit skill"
                          onClick={() => editSkill(skill)}
                          className="rounded-lg p-2 text-blue-600 hover:bg-blue-50"
                        >
                          <Pencil size={16} />
                        </button>

                        <button
                          type="button"
                          aria-label="Delete skill"
                          onClick={() => void deleteSkill(skill.id)}
                          className="rounded-lg p-2 text-red-600 hover:bg-red-50"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No skills have been recorded." />
              )}
            </Section>

            <Section
              title="Qualifications and Certifications"
              action={
                <button
                  type="button"
                  onClick={() => {
                    setEditingQualification(null);
                    setQualificationForm({
                      record_type: "QUALIFICATION",
                      title: "",
                      issuing_organisation: "",
                      credential_number: "",
                      issued_on: "",
                      expires_on: "",
                      notes: "",
                    });
                  }}
                  className={`${buttonClass} bg-blue-600 text-white`}
                >
                  <Plus size={16} />
                  Add Record
                </button>
              }
            >
              <div className="mb-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h4 className="mb-3 font-medium text-slate-800">
                  {editingQualification ? "Edit Record" : "Add Qualification / Certification"}
                </h4>

                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-sm font-medium text-slate-700">
                    Record Type
                    <select
                      className={inputClass}
                      value={qualificationForm.record_type}
                      onChange={(event) =>
                        setQualificationForm({
                          ...qualificationForm,
                          record_type: event.target.value,
                        })
                      }
                    >
                      <option value="QUALIFICATION">Qualification</option>
                      <option value="CERTIFICATION">Certification</option>
                    </select>
                  </label>

                  <Field
                    label="Title"
                    value={qualificationForm.title}
                    onChange={(value) =>
                      setQualificationForm({
                        ...qualificationForm,
                        title: value,
                      })
                    }
                  />

                  <Field
                    label="Issuing Organisation"
                    value={qualificationForm.issuing_organisation}
                    onChange={(value) =>
                      setQualificationForm({
                        ...qualificationForm,
                        issuing_organisation: value,
                      })
                    }
                  />

                  <Field
                    label="Credential Number"
                    value={qualificationForm.credential_number}
                    onChange={(value) =>
                      setQualificationForm({
                        ...qualificationForm,
                        credential_number: value,
                      })
                    }
                  />

                  <Field
                    label="Issue Date"
                    type="date"
                    value={qualificationForm.issued_on}
                    onChange={(value) =>
                      setQualificationForm({
                        ...qualificationForm,
                        issued_on: value,
                      })
                    }
                  />

                  <Field
                    label="Expiry Date"
                    type="date"
                    value={qualificationForm.expires_on}
                    onChange={(value) =>
                      setQualificationForm({
                        ...qualificationForm,
                        expires_on: value,
                      })
                    }
                  />
                </div>

                <label className="mt-3 block text-sm font-medium text-slate-700">
                  Notes
                  <textarea
                    rows={3}
                    className={inputClass}
                    value={qualificationForm.notes}
                    onChange={(event) =>
                      setQualificationForm({
                        ...qualificationForm,
                        notes: event.target.value,
                      })
                    }
                  />
                </label>

                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void saveQualification()}
                  className={`${buttonClass} mt-3 bg-green-600 text-white`}
                >
                  <Save size={16} />
                  Save Record
                </button>
              </div>

              {qualifications.length ? (
                <div className="space-y-3">
                  {qualifications.map((record) => (
                    <div
                      key={record.id}
                      className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-slate-200 p-4"
                    >
                      <div>
                        <p className="font-medium text-slate-900">
                          {record.title}
                        </p>

                        <p className="mt-1 text-sm text-slate-500">
                          {titleCase(record.record_type)}
                          {record.issuing_organisation
                            ? ` · ${record.issuing_organisation}`
                            : ""}
                        </p>

                        {record.credential_number && (
                          <p className="mt-1 text-xs text-slate-500">
                            Credential: {record.credential_number}
                          </p>
                        )}

                        <p className="mt-1 text-xs text-slate-500">
                          {record.issued_on
                            ? `Issued ${formatDate(record.issued_on)}`
                            : "Issue date not provided"}
                          {record.expires_on
                            ? ` · Expires ${formatDate(record.expires_on)}`
                            : ""}
                        </p>

                        {record.notes && (
                          <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
                            {record.notes}
                          </p>
                        )}
                      </div>

                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => editQualification(record)}
                          className="rounded-lg p-2 text-blue-600 hover:bg-blue-50"
                          aria-label="Edit qualification"
                        >
                          <Pencil size={16} />
                        </button>

                        <button
                          type="button"
                          onClick={() => void deleteQualification(record.id)}
                          className="rounded-lg p-2 text-red-600 hover:bg-red-50"
                          aria-label="Delete qualification"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No qualifications or certifications have been recorded." />
              )}
            </Section>

            <Section
              title="Availability"
              action={
                <button
                  type="button"
                  onClick={() => {
                    setEditingAvailability(null);
                    setAvailabilityForm({
                      day_of_week: "MONDAY",
                      start_time: "09:00",
                      end_time: "17:00",
                      availability_status: "AVAILABLE",
                      preferred_location: "",
                      willing_to_travel: false,
                      available_regions: "",
                    });
                  }}
                  className={`${buttonClass} bg-blue-600 text-white`}
                >
                  <Plus size={16} />
                  Add Availability
                </button>
              }
            >
              <div className="mb-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h4 className="mb-3 font-medium text-slate-800">
                  {editingAvailability ? "Edit Availability" : "Add Availability"}
                </h4>

                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <label className="block text-sm font-medium text-slate-700">
                    Day
                    <select
                      className={inputClass}
                      value={availabilityForm.day_of_week}
                      onChange={(event) =>
                        setAvailabilityForm({
                          ...availabilityForm,
                          day_of_week: event.target.value,
                        })
                      }
                    >
                      {DAYS.map((day) => (
                        <option key={day} value={day}>
                          {titleCase(day)}
                        </option>
                      ))}
                    </select>
                  </label>

                  <Field
                    label="Start Time"
                    type="time"
                    value={availabilityForm.start_time}
                    onChange={(value) =>
                      setAvailabilityForm({
                        ...availabilityForm,
                        start_time: value,
                      })
                    }
                  />

                  <Field
                    label="End Time"
                    type="time"
                    value={availabilityForm.end_time}
                    onChange={(value) =>
                      setAvailabilityForm({
                        ...availabilityForm,
                        end_time: value,
                      })
                    }
                  />

                  <label className="block text-sm font-medium text-slate-700">
                    Availability Status
                    <select
                      className={inputClass}
                      value={availabilityForm.availability_status}
                      onChange={(event) =>
                        setAvailabilityForm({
                          ...availabilityForm,
                          availability_status: event.target.value,
                        })
                      }
                    >
                      <option value="AVAILABLE">Available</option>
                      <option value="PARTIALLY_AVAILABLE">
                        Partially Available
                      </option>
                      <option value="UNAVAILABLE">Unavailable</option>
                    </select>
                  </label>

                  <Field
                    label="Preferred Location"
                    value={availabilityForm.preferred_location}
                    onChange={(value) =>
                      setAvailabilityForm({
                        ...availabilityForm,
                        preferred_location: value,
                      })
                    }
                  />

                  <Field
                    label="Available Regions (comma separated)"
                    value={availabilityForm.available_regions}
                    onChange={(value) =>
                      setAvailabilityForm({
                        ...availabilityForm,
                        available_regions: value,
                      })
                    }
                  />
                </div>

                <label className="mt-3 flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={availabilityForm.willing_to_travel}
                    onChange={(event) =>
                      setAvailabilityForm({
                        ...availabilityForm,
                        willing_to_travel: event.target.checked,
                      })
                    }
                  />
                  Willing to travel
                </label>

                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void saveAvailability()}
                  className={`${buttonClass} mt-3 bg-green-600 text-white`}
                >
                  <Save size={16} />
                  Save Availability
                </button>
              </div>

              {availability.length ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  {availability.map((slot) => (
                    <div
                      key={slot.id}
                      className="rounded-lg border border-slate-200 p-4"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-medium text-slate-900">
                            {titleCase(slot.day_of_week)}
                          </p>

                          <p className="mt-1 text-sm text-slate-500">
                            {slot.start_time.slice(0, 5)} –{" "}
                            {slot.end_time.slice(0, 5)}
                          </p>
                        </div>

                        <div className="flex gap-1">
                          <button
                            type="button"
                            onClick={() => editAvailability(slot)}
                            className="rounded-lg p-2 text-blue-600 hover:bg-blue-50"
                            aria-label="Edit availability"
                          >
                            <Pencil size={16} />
                          </button>

                          <button
                            type="button"
                            onClick={() => void deleteAvailability(slot.id)}
                            className="rounded-lg p-2 text-red-600 hover:bg-red-50"
                            aria-label="Delete availability"
                          >
                            <Trash2 size={16} />
                          </button>
                        </div>
                      </div>

                      <p className="mt-2 text-sm text-slate-600">
                        {titleCase(
                          slot.availability_status ||
                            (slot.is_available ? "AVAILABLE" : "UNAVAILABLE"),
                        )}
                      </p>

                      {slot.preferred_location && (
                        <p className="mt-1 text-xs text-slate-500">
                          Location: {slot.preferred_location}
                        </p>
                      )}

                      <p className="mt-1 text-xs text-slate-500">
                        Travel: {slot.willing_to_travel ? "Yes" : "No"}
                      </p>

                      {slot.available_regions?.length ? (
                        <p className="mt-1 text-xs text-slate-500">
                          Regions: {slot.available_regions.join(", ")}
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No availability has been recorded." />
              )}
            </Section>

            <Section title="Documents">
              <div className="mb-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h4 className="mb-3 font-medium text-slate-800">
                  Upload Document
                </h4>

                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-sm font-medium text-slate-700">
                    Document Type
                    <select
                      className={inputClass}
                      value={documentType}
                      onChange={(event) =>
                        setDocumentType(event.target.value as DocumentType)
                      }
                    >
                      {DOCUMENT_TYPES.map((type) => (
                        <option key={type} value={type}>
                          {titleCase(type)}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="block text-sm font-medium text-slate-700">
                    Select File
                    <input
                      id="trainer-document-input"
                      type="file"
                      accept=".doc,.docx,.jpeg,.jpg,.pdf,.png,.rtf"
                      className={inputClass}
                      onChange={(event) =>
                        setDocumentFile(event.target.files?.[0] || null)
                      }
                    />
                  </label>
                </div>

                <button
                  type="button"
                  disabled={!documentFile || documentBusy}
                  onClick={() => void uploadDocument()}
                  className={`${buttonClass} mt-3 bg-blue-600 text-white hover:bg-blue-700`}
                >
                  <Upload size={16} />
                  {documentBusy ? "Uploading..." : "Upload Document"}
                </button>

                <p className="mt-2 text-xs text-slate-500">
                  Supported: DOC, DOCX, JPEG, JPG, PDF, PNG and RTF.
                  Maximum size: 10 MB.
                </p>
              </div>

              {documents.length ? (
                <div className="space-y-3">
                  {documents.map((document) => (
                    <div
                      key={document.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4"
                    >
                      <div className="flex items-start gap-3">
                        <FileText className="mt-0.5 h-5 w-5 text-blue-600" />

                        <div>
                          <p className="font-medium text-slate-900">
                            {document.original_filename}
                          </p>

                          <p className="mt-1 text-xs text-slate-500">
                            {titleCase(document.document_type)} ·{" "}
                            {document.file_format} ·{" "}
                            {(document.file_size / 1024).toFixed(1)} KB ·{" "}
                            {formatDate(document.uploaded_at)}
                          </p>
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={() => void downloadDocument(document)}
                        className={`${buttonClass} border border-blue-200 text-blue-700 hover:bg-blue-50`}
                      >
                        Download
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No documents have been uploaded." />
              )}
            </Section>

            <Section title="Training Assignments">
              {assignments.length ? (
                <div className="space-y-3">
                  {assignments.map((assignment) => (
                    <div
                      key={assignment.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4"
                    >
                      <div>
                        <p className="font-medium text-slate-900">
                          {assignment.assignment_title}
                        </p>

                        <p className="mt-1 text-sm text-slate-500">
                          Program #{assignment.training_program_id} ·{" "}
                          {formatDate(assignment.start_date)}
                          {assignment.end_date
                            ? ` – ${formatDate(assignment.end_date)}`
                            : ""}
                        </p>
                      </div>

                      <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
                        {titleCase(assignment.assignment_status)}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No training assignments have been recorded." />
              )}
            </Section>

            <Section title="Activity History">
              {activity.length ? (
                <div className="space-y-3">
                  {activity.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-lg border border-slate-200 p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="font-medium text-slate-900">
                          {titleCase(item.action)}
                        </p>

                        <p className="text-xs text-slate-500">
                          {formatDate(item.created_at)}
                        </p>
                      </div>

                      {item.description && (
                        <p className="mt-2 text-sm text-slate-600">
                          {item.description}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No trainer activity has been recorded." />
              )}
            </Section>

            <div className="mt-8 border-t border-slate-100 pt-6">
              <p className="text-xs text-slate-500">
                Profile created: {formatDate(trainer.created_at)}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Last updated: {formatDate(trainer.updated_at)}
              </p>
              {trainer.created_by_name && (
                <p className="mt-1 text-xs text-slate-500">
                  Added by: {trainer.created_by_name}
                </p>
              )}
            </div>
          </>
        )}
      </section>
    </div>
  );
}