import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { X, Building2, Loader2 } from "lucide-react";
import api from "../../services/api";
import { getApiErrorMessage } from "../../services/apiError";

type InstitutionType = "SCHOOL" | "COLLEGE";

interface SchoolDetails {
  school_type: string;
  education_board: string;
  medium_of_instruction: string;
  grades: string[];
  student_strength: string;
  academic_year: string;
  facilities: string[];
  notes: string;
}

interface CollegeDetails {
  college_type: string;
  affiliated_university: string;
  accreditation: string;
  departments: string[];
  courses: string[];
  student_strength: string;
  notes: string;
}

interface InstitutionData {
  id: number;
  name: string;
  institution_type: InstitutionType;
  official_name?: string | null;
  website?: string | null;
  official_email?: string | null;
  phone?: string | null;
  alternate_phone?: string | null;
  country?: string | null;
  state: string | null;
  district?: string | null;
  city: string | null;
  locality?: string | null;
  pincode: string | null;
  address: string | null;
  source?: string | null;
  assigned_employee_id?: number | null;
  notes?: string | null;
  school_details?: {
    school_type?: string | null;
    education_board?: string | null;
    medium_of_instruction?: string | null;
    grades?: string[] | null;
    student_strength?: string | number | null;
    academic_year?: string | null;
    facilities?: string[] | null;
    notes?: string | null;
  } | null;
  college_details?: {
    college_type?: string | null;
    affiliated_university?: string | null;
    accreditation?: string | null;
    departments?: string[] | null;
    courses?: string[] | null;
    student_strength?: string | number | null;
    notes?: string | null;
  } | null;
}

interface InstitutionFormProps {
  onClose: () => void;
  onSuccess: () => void;
  institution?: InstitutionData | null;
}

interface FormState {
  name: string;
  institution_type: InstitutionType;
  official_name: string;
  website: string;
  official_email: string;
  phone: string;
  alternate_phone: string;
  country: string;
  state: string;
  district: string;
  city: string;
  locality: string;
  pincode: string;
  address: string;
  source: string;
  assigned_employee_id: string;
  notes: string;
}

const emptySchoolDetails: SchoolDetails = {
  school_type: "",
  education_board: "",
  medium_of_instruction: "",
  grades: [],
  student_strength: "",
  academic_year: "",
  facilities: [],
  notes: "",
};

const emptyCollegeDetails: CollegeDetails = {
  college_type: "",
  affiliated_university: "",
  accreditation: "",
  departments: [],
  courses: [],
  student_strength: "",
  notes: "",
};

interface ApiErrorResponse {
  detail?: string | Array<{ msg?: string; loc?: (string | number)[] }>;
}

interface AssignableUser {
  id: number;
  full_name: string;
  role: string;
}

interface AssignableUserResponse {
  users: AssignableUser[];
}

const splitList = (value: string) =>
  value.split(",").map((item) => item.trim()).filter(Boolean);

const joinList = (value?: string[]) => (value ?? []).join(", ");

// Remove accidental whitespace and empty entries before sending list fields.
const cleanList = (value: string[]) =>
  value.map((item) => item.trim()).filter(Boolean);

const inputClass =
  "mt-1.5 h-11 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-800 outline-none transition focus:border-blue-400 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-100 disabled:opacity-70";

const textAreaClass =
  "mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-3 text-sm text-slate-800 outline-none transition focus:border-blue-400 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-100 disabled:opacity-70";

interface FieldProps {
  label: string;
  name: string;
  value: string;
  onChange: (
    event: ChangeEvent<
      HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement
    >,
  ) => void;
  required?: boolean;
  placeholder?: string;
  type?: string;
  maxLength?: number;
}

function Field({
  label,
  name,
  value,
  onChange,
  required = false,
  placeholder,
  type = "text",
  maxLength,
}: FieldProps) {
  return (
    <div>
      <label htmlFor={name} className="text-sm font-medium text-slate-700">
        {label}{required ? " *" : ""}
      </label>
      <input
        id={name}
        name={name}
        type={type}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        maxLength={maxLength}
        required={required}
        className={inputClass}
      />
    </div>
  );
}

interface ListFieldProps {
  label: string;
  value: string[];
  onChange: (items: string[]) => void;
  placeholder: string;
}

function ListField({ label, value, onChange, placeholder }: ListFieldProps) {
  return (
    <div>
      <label className="text-sm font-medium text-slate-700">{label}</label>
      <input
        value={joinList(value)}
        onChange={(event) => onChange(splitList(event.target.value))}
        placeholder={placeholder}
        className={inputClass}
      />
      <p className="mt-1 text-xs text-slate-500">
        Separate entries with commas.
      </p>
    </div>
  );
}

export default function InstitutionForm({
  onClose,
  onSuccess,
  institution = null,
}: InstitutionFormProps) {
  const isEditMode = Boolean(institution);

  const [form, setForm] = useState<FormState>({
    name: institution?.name ?? "",
    institution_type: institution?.institution_type ?? "SCHOOL",
    official_name: institution?.official_name ?? "",
    website: institution?.website ?? "",
    official_email: institution?.official_email ?? "",
    phone: institution?.phone ?? "",
    alternate_phone: institution?.alternate_phone ?? "",
    country: institution?.country ?? "India",
    state: institution?.state ?? "",
    district: institution?.district ?? "",
    city: institution?.city ?? "",
    locality: institution?.locality ?? "",
    pincode: institution?.pincode ?? "",
    address: institution?.address ?? "",
    source: institution?.source ?? "",
    assigned_employee_id: institution?.assigned_employee_id?.toString() ?? "",
    notes: institution?.notes ?? "",
  });

  const [school, setSchool] = useState<SchoolDetails>({
    ...emptySchoolDetails,
    school_type: institution?.school_details?.school_type ?? "",
    education_board: institution?.school_details?.education_board ?? "",
    medium_of_instruction:
      institution?.school_details?.medium_of_instruction ?? "",
    grades: institution?.school_details?.grades ?? [],
    student_strength:
      institution?.school_details?.student_strength?.toString() ?? "",
    academic_year: institution?.school_details?.academic_year ?? "",
    facilities: institution?.school_details?.facilities ?? [],
    notes: institution?.school_details?.notes ?? "",
  });

  const [college, setCollege] = useState<CollegeDetails>({
    ...emptyCollegeDetails,
    college_type: institution?.college_details?.college_type ?? "",
    affiliated_university:
      institution?.college_details?.affiliated_university ?? "",
    accreditation: institution?.college_details?.accreditation ?? "",
    departments: institution?.college_details?.departments ?? [],
    courses: institution?.college_details?.courses ?? [],
    student_strength:
      institution?.college_details?.student_strength?.toString() ?? "",
    notes: institution?.college_details?.notes ?? "",
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [employees, setEmployees] = useState<AssignableUser[]>([]);
  const [employeesLoading, setEmployeesLoading] = useState(false);
  const [employeesError, setEmployeesError] = useState("");
  const [employeesRefresh, setEmployeesRefresh] = useState(0);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(async () => {
      if (!active) return;
      setEmployeesLoading(true);
      setEmployeesError("");
      try {
        const response = await api.get<AssignableUserResponse>(
          "/leads/assignable-users",
        );
        if (active) setEmployees(response.data.users ?? []);
      } catch (requestError: unknown) {
        if (active) {
          setEmployeesError(
            getApiErrorMessage(requestError, "Unable to load assignable employees."),
          );
        }
      } finally {
        if (active) setEmployeesLoading(false);
      }
    });
    return () => {
      active = false;
    };
  }, [employeesRefresh]);

  const handleChange = (
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>
  ) => {
    const { name, value } = event.target;
    setForm((previous) => ({ ...previous, [name]: value }));
    setError("");
  };

  const handleSchoolChange = (
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>
  ) => {
    const { name, value } = event.target;
    setSchool((previous) => ({ ...previous, [name]: value }));
    setError("");
  };

  const handleCollegeChange = (
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>
  ) => {
    const { name, value } = event.target;
    setCollege((previous) => ({ ...previous, [name]: value }));
    setError("");
  };

  const getErrorMessage = (err: unknown): string => {
    const detail = (
      err as { response?: { data?: ApiErrorResponse } }
    )?.response?.data?.detail;

    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail.map((item) => item.msg).filter(Boolean).join(", ") ||
        "Please check the submitted information.";
    }
    return isEditMode
      ? "Unable to update institution. Please check your details."
      : "Unable to create institution. Please check your details.";
  };

  const validateForm = () => {
    if (form.name.trim().length < 2) {
      setError("Institution name must contain at least 2 characters.");
      return false;
    }
    if (!form.state.trim() || !form.district.trim() || !form.city.trim()) {
      setError("State, District and City are required.");
      return false;
    }
    if (form.name.trim().length > 200) {
      setError("Institution name cannot exceed 200 characters.");
      return false;
    }
    if (form.pincode.trim() && !/^[0-9]{6}$/.test(form.pincode.trim())) {
      setError("Please enter a valid 6-digit PIN code.");
      return false;
    }
    if (form.official_email.trim() &&
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.official_email.trim())) {
      setError("Please enter a valid official email address.");
      return false;
    }
    if (form.website.trim() &&
      !/^(https?:\/\/)?([\w-]+\.)+[\w-]{2,}(\/.*)?$/i.test(form.website.trim())) {
      setError("Please enter a valid website URL.");
      return false;
    }
    const strength = form.institution_type === "SCHOOL"
      ? school.student_strength.trim()
      : college.student_strength.trim();
    if (
      strength &&
      (!/^\d+$/.test(strength) ||
        !Number.isSafeInteger(Number(strength)))
    ) {
      setError("Student strength must be a valid non-negative whole number.");
      return false;
    }
    return true;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    if (loading || !validateForm()) return;

    const commonPayload = {
      name: form.name.trim(),
      institution_type: form.institution_type,
      official_name: form.official_name.trim() || null,
      website: form.website.trim() || null,
      official_email: form.official_email.trim() || null,
      phone: form.phone.trim() || null,
      alternate_phone: form.alternate_phone.trim() || null,
      country: form.country.trim() || "India",
      state: form.state.trim(),
      district: form.district.trim(),
      city: form.city.trim(),
      locality: form.locality.trim() || null,
      pincode: form.pincode.trim() || null,
      address: form.address.trim() || null,
      source: form.source.trim() || null,
      assigned_employee_id: form.assigned_employee_id.trim()
        ? Number(form.assigned_employee_id.trim())
        : null,
      notes: form.notes.trim() || null,
    };

    const schoolPayload = {
      school_type: school.school_type.trim() || null,
      education_board: school.education_board.trim() || null,
      medium_of_instruction: school.medium_of_instruction.trim() || null,
      grades: cleanList(school.grades),
      student_strength: school.student_strength.trim()
        ? Number(school.student_strength.trim())
        : null,
      academic_year: school.academic_year.trim() || null,
      facilities: cleanList(school.facilities),
      notes: school.notes.trim() || null,
    };

    const collegePayload = {
      college_type: college.college_type.trim() || null,
      affiliated_university: college.affiliated_university.trim() || null,
      accreditation: college.accreditation.trim() || null,
      departments: cleanList(college.departments),
      courses: cleanList(college.courses),
      student_strength: college.student_strength.trim()
        ? Number(college.student_strength.trim())
        : null,
      notes: college.notes.trim() || null,
    };

    setLoading(true);
    try {
      const payload = {
        ...commonPayload,
        ...(form.institution_type === "SCHOOL"
          ? { school_details: schoolPayload }
          : { college_details: collegePayload }),
      };

      if (isEditMode && institution) {
        await api.put(`/institutions/${institution.id}`, payload);
      } else {
        await api.post("/institutions/", payload);
      }
      onSuccess();
    } catch (err: unknown) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-900/50 p-4">
      <div className="my-auto w-full max-w-3xl overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-blue-50 p-2.5 text-blue-600">
              <Building2 size={22} />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900">
                {isEditMode ? "Edit Institution" : "Add Institution"}
              </h2>
              <p className="text-xs text-slate-500">
                Register or update school and college information.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            aria-label="Close form"
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50"
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <fieldset disabled={loading} className="contents">
          <div className="max-h-[65vh] space-y-6 overflow-y-auto p-6">
            {error && (
              <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <section className="space-y-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Basic Information
              </h3>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="institution_type" className="text-sm font-medium text-slate-700">
                    Institution Category *
                  </label>
                  <select
                    id="institution_type"
                    name="institution_type"
                    value={form.institution_type}
                    onChange={handleChange}
                    disabled={loading || isEditMode}
                    className={inputClass}
                  >
                    <option value="SCHOOL">School</option>
                    <option value="COLLEGE">College</option>
                  </select>
                </div>
                <Field label="Institution Name" name="name" value={form.name} onChange={handleChange} required maxLength={200} placeholder="Enter institution name" />
                <Field label="Official Institution Name" name="official_name" value={form.official_name} onChange={handleChange} maxLength={255} />
                <Field label="Website" name="website" value={form.website} onChange={handleChange} placeholder="https://example.edu.in" maxLength={255} />
                <Field label="Official Email" name="official_email" value={form.official_email} onChange={handleChange} type="email" />
                <Field label="Contact Number" name="phone" value={form.phone} onChange={handleChange} maxLength={20} />
                <Field label="Alternate Contact Number" name="alternate_phone" value={form.alternate_phone} onChange={handleChange} maxLength={20} />
                <Field label="Country" name="country" value={form.country} onChange={handleChange} required maxLength={100} />
              </div>
            </section>

            <section className="space-y-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Location Details
              </h3>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field label="State" name="state" value={form.state} onChange={handleChange} required maxLength={100} />
                <Field label="District" name="district" value={form.district} onChange={handleChange} required maxLength={100} />
                <Field label="City / Town" name="city" value={form.city} onChange={handleChange} required maxLength={100} />
                <Field label="Locality / Area" name="locality" value={form.locality} onChange={handleChange} maxLength={150} />
                <Field label="PIN Code" name="pincode" value={form.pincode} onChange={handleChange} maxLength={6} />
              </div>
              <div>
                <label htmlFor="address" className="text-sm font-medium text-slate-700">
                  Complete Address
                </label>
                <textarea
                  id="address"
                  name="address"
                  value={form.address}
                  onChange={handleChange}
                  rows={3}
                  maxLength={1000}
                  disabled={loading}
                  className={textAreaClass}
                />
              </div>
            </section>

            <section className="space-y-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Source and Ownership
              </h3>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="source" className="text-sm font-medium text-slate-700">Institution Source</label>
                  <select id="source" name="source" value={form.source} onChange={handleChange} disabled={loading} className={inputClass}>
                    <option value="">Select source</option>
                    <option value="DIRECT_OUTREACH">Direct Outreach</option>
                    <option value="EXHIBITION_EVENT">Exhibition / Event</option>
                    <option value="REFERRAL">Referral</option>
                    <option value="WEBSITE_ENQUIRY">Website Enquiry</option>
                    <option value="EXISTING_CONTACT">Existing Contact</option>
                    <option value="OTHER">Other</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="assigned_employee_id" className="text-sm font-medium text-slate-700">
                    Assigned Employee
                  </label>
                  <select
                    id="assigned_employee_id"
                    name="assigned_employee_id"
                    value={form.assigned_employee_id}
                    onChange={handleChange}
                    className={inputClass}
                  >
                    <option value="">Unassigned</option>
                    {form.assigned_employee_id &&
                      !employees.some((employee) => String(employee.id) === form.assigned_employee_id) && (
                        <option value={form.assigned_employee_id}>
                          Existing assignment #{form.assigned_employee_id}
                        </option>
                      )}
                    {employees.map((employee) => (
                      <option key={employee.id} value={employee.id}>
                        {employee.full_name} · {employee.role}
                      </option>
                    ))}
                  </select>
                  {employeesLoading && (
                    <p className="mt-1 text-xs text-slate-500">Loading employees...</p>
                  )}
                  {employeesError && (
                    <div className="mt-1 flex items-center justify-between gap-2 text-xs text-red-600">
                      <span>{employeesError}</span>
                      <button
                        type="button"
                        onClick={() => setEmployeesRefresh((value) => value + 1)}
                        className="font-semibold underline"
                      >
                        Retry
                      </button>
                    </div>
                  )}
                </div>
              </div>
              <div>
                <label htmlFor="notes" className="text-sm font-medium text-slate-700">Additional Notes</label>
                <textarea id="notes" name="notes" value={form.notes} onChange={handleChange} rows={3} disabled={loading} className={textAreaClass} />
              </div>
            </section>

            {form.institution_type === "SCHOOL" ? (
              <section className="space-y-4 rounded-xl border border-blue-100 bg-blue-50/40 p-4">
                <h3 className="text-sm font-semibold uppercase tracking-wide text-blue-700">School Information</h3>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="school_type" className="text-sm font-medium text-slate-700">School Type</label>
                    <select id="school_type" name="school_type" value={school.school_type} onChange={handleSchoolChange} disabled={loading} className={inputClass}>
                      <option value="">Select type</option>
                      <option value="GOVERNMENT">Government</option>
                      <option value="PRIVATE">Private</option>
                      <option value="AIDED">Aided</option>
                      <option value="OTHER">Other</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="education_board" className="text-sm font-medium text-slate-700">Education Board</label>
                    <select id="education_board" name="education_board" value={school.education_board} onChange={handleSchoolChange} disabled={loading} className={inputClass}>
                      <option value="">Select board</option>
                      <option value="CBSE">CBSE</option>
                      <option value="ICSE">ICSE</option>
                      <option value="STATE_BOARD">State Board</option>
                      <option value="OTHER">Other</option>
                    </select>
                  </div>
                  <Field label="Medium of Instruction" name="medium_of_instruction" value={school.medium_of_instruction} onChange={handleSchoolChange} />
                  <Field label="Academic Year" name="academic_year" value={school.academic_year} onChange={handleSchoolChange} placeholder="2026-2027" maxLength={30} />
                  <Field label="Approximate Student Strength" name="student_strength" value={school.student_strength} onChange={handleSchoolChange} type="number" />
                </div>
                <ListField label="Grades / Classes Offered" value={school.grades} onChange={(items) => setSchool((prev) => ({ ...prev, grades: items }))} placeholder="e.g. Nursery, 1, 2, 3" />
                <ListField label="Available Facilities" value={school.facilities} onChange={(items) => setSchool((prev) => ({ ...prev, facilities: items }))} placeholder="e.g. Library, Computer Lab, Sports Ground" />
                <div>
                  <label htmlFor="school_notes" className="text-sm font-medium text-slate-700">School Notes</label>
                  <textarea id="school_notes" value={school.notes} onChange={(event) => setSchool((prev) => ({ ...prev, notes: event.target.value }))} rows={2} disabled={loading} className={textAreaClass} />
                </div>
              </section>
            ) : (
              <section className="space-y-4 rounded-xl border border-violet-100 bg-violet-50/40 p-4">
                <h3 className="text-sm font-semibold uppercase tracking-wide text-violet-700">College Information</h3>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="college_type" className="text-sm font-medium text-slate-700">College Type</label>
                    <select id="college_type" name="college_type" value={college.college_type} onChange={handleCollegeChange} disabled={loading} className={inputClass}>
                      <option value="">Select type</option>
                      <option value="ENGINEERING">Engineering</option>
                      <option value="ARTS">Arts</option>
                      <option value="SCIENCE">Science</option>
                      <option value="COMMERCE">Commerce</option>
                      <option value="POLYTECHNIC">Polytechnic</option>
                      <option value="OTHER">Other</option>
                    </select>
                  </div>
                  <Field label="Affiliated University" name="affiliated_university" value={college.affiliated_university} onChange={handleCollegeChange} maxLength={255} />
                  <Field label="Accreditation" name="accreditation" value={college.accreditation} onChange={handleCollegeChange} maxLength={150} />
                  <Field label="Approximate Student Strength" name="student_strength" value={college.student_strength} onChange={handleCollegeChange} type="number" />
                </div>
                <ListField label="Departments" value={college.departments} onChange={(items) => setCollege((prev) => ({ ...prev, departments: items }))} placeholder="e.g. Computer, Mechanical, Civil" />
                <ListField label="Courses / Programs Offered" value={college.courses} onChange={(items) => setCollege((prev) => ({ ...prev, courses: items }))} placeholder="e.g. BE Computer, BSc, BCom" />
                <div>
                  <label htmlFor="college_notes" className="text-sm font-medium text-slate-700">College Notes</label>
                  <textarea id="college_notes" value={college.notes} onChange={(event) => setCollege((prev) => ({ ...prev, notes: event.target.value }))} rows={2} disabled={loading} className={textAreaClass} />
                </div>
              </section>
            )}


          </div>

          <div className="flex justify-end gap-3 border-t border-slate-100 bg-slate-50 px-6 py-4">
            <button type="button" onClick={onClose} disabled={loading} className="rounded-lg border border-slate-200 bg-white px-5 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50">
              Cancel
            </button>
            <button type="submit" disabled={loading} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60">
              {loading && <Loader2 size={16} className="animate-spin" />}
              {loading ? "Saving..." : isEditMode ? "Update Institution" : "Save Institution"}
            </button>
          </div>
          </fieldset>
        </form>
      </div>
    </div>
  );
}