import { useEffect, useRef, useState } from "react";
import { ImagePlus, Trash2, Upload, X } from "lucide-react";

import api from "../../services/api";
import { getApiErrorMessage } from "../../services/apiError";
import ProfileAvatar from "./ProfileAvatar";

interface ProfilePhotoManagerProps {
  fullName: string;
  photoUrl?: string | null;
  uploadUrl: string;
  deleteUrl: string;
  onChanged: () => Promise<void> | void;
}

interface PhotoConfiguration {
  max_size_bytes: number;
  accepted_mime_types: string[];
}

const DEFAULT_ACCEPTED_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
];

export default function ProfilePhotoManager({
  fullName,
  photoUrl,
  uploadUrl,
  deleteUrl,
  onChanged,
}: ProfilePhotoManagerProps) {
  const fileInput = useRef<HTMLInputElement | null>(null);
  const previewUrlRef = useRef<string | null>(null);

  const [configuration, setConfiguration] =
    useState<PhotoConfiguration | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const [progress, setProgress] = useState<number | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Clear the previous preview URL.
  function clearPreview() {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
      previewUrlRef.current = null;
    }

    setPreviewUrl(null);
  }

  // Create a preview when the user selects an image.
  function updatePreview(selectedFile: File) {
    clearPreview();

    const objectUrl = URL.createObjectURL(selectedFile);

    previewUrlRef.current = objectUrl;
    setPreviewUrl(objectUrl);
  }

  // Clean up the preview URL when the component unmounts.
  useEffect(() => {
    return () => {
      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current);
        previewUrlRef.current = null;
      }
    };
  }, []);

  // Load photo upload configuration.
  useEffect(() => {
    let active = true;

    async function loadConfiguration() {
      try {
        const response = await api.get<PhotoConfiguration>(
          "/profile-photos/config"
        );

        if (!active) return;

        setConfiguration(response.data);
        setError("");
      } catch (requestError: unknown) {
        if (!active) return;

        setError(
          getApiErrorMessage(
            requestError,
            "Photo upload settings could not be loaded."
          )
        );
      }
    }

    void loadConfiguration();

    return () => {
      active = false;
    };
  }, []);

  // Accepted file types from the configuration API.
  const acceptedTypes =
    configuration?.accepted_mime_types?.length
      ? configuration.accepted_mime_types
      : DEFAULT_ACCEPTED_TYPES;

  const acceptedMimeTypes = acceptedTypes.join(",");

  // Maximum file size in bytes.
  const maxFileSize = configuration?.max_size_bytes ?? 0;

  // Format maximum file size.
  const formattedMaxSize = maxFileSize
    ? `${Math.ceil(maxFileSize / 1024 / 1024)} MB`
    : "configured size";

  // Reset file selection.
  function resetFileSelection() {
    clearPreview();

    setFile(null);
    setProgress(null);

    if (fileInput.current) {
      fileInput.current.value = "";
    }
  }

  // Validate and select an image.
  function chooseFile(selected: File | undefined) {
    setError("");
    setNotice("");
    setProgress(null);

    if (!selected) {
      resetFileSelection();
      return;
    }

    if (!acceptedTypes.includes(selected.type)) {
      resetFileSelection();

      setError("Choose a JPG, PNG, or WEBP image.");
      return;
    }

    if (maxFileSize > 0 && selected.size > maxFileSize) {
      resetFileSelection();

      setError(
        `The image exceeds the ${formattedMaxSize} limit.`
      );
      return;
    }

    setFile(selected);
    updatePreview(selected);
  }

  // Upload selected profile photograph.
  async function uploadPhoto() {
    if (!file || !configuration || busy) {
      return;
    }

    if (!acceptedTypes.includes(file.type)) {
      setError("This image format is not supported.");
      return;
    }

    if (maxFileSize > 0 && file.size > maxFileSize) {
      setError(
        `The image exceeds the ${formattedMaxSize} limit.`
      );
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");
    setProgress(0);

    try {
      await api.post(uploadUrl, file, {
        params: {
          filename: file.name,
        },

        headers: {
          "Content-Type": file.type,
        },

        onUploadProgress: (event) => {
          if (event.total) {
            const percentage = Math.round(
              (event.loaded / event.total) * 100
            );

            setProgress(percentage);
          }
        },
      });

      resetFileSelection();

      await onChanged();

      setNotice("Profile photograph updated.");
    } catch (requestError: unknown) {
      setProgress(null);

      setError(
        getApiErrorMessage(
          requestError,
          "The photograph could not be uploaded."
        )
      );
    } finally {
      setBusy(false);
    }
  }

  // Remove existing profile photograph.
  async function deletePhoto() {
    if (busy || !photoUrl) {
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");

    try {
      await api.delete(deleteUrl);

      resetFileSelection();

      await onChanged();

      setNotice("Profile photograph removed.");
    } catch (requestError: unknown) {
      setError(
        getApiErrorMessage(
          requestError,
          "The photograph could not be removed."
        )
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-slate-50 p-4">
      <div className="flex flex-wrap items-center gap-4">

        {/* Profile photograph preview */}
        <ProfileAvatar
          fullName={fullName}
          photoUrl={previewUrl || photoUrl}
          size="lg"
        />

        <div className="min-w-0 flex-1">

          <p className="font-semibold text-slate-800">
            Profile photograph
          </p>

          <p className="mt-1 text-xs text-slate-500">
            JPG, PNG, or WEBP. Maximum {formattedMaxSize}.
          </p>

          {/* File selection and actions */}
          <div className="mt-3 flex flex-wrap gap-2">

            <input
              ref={fileInput}
              type="file"
              accept={`${acceptedMimeTypes},.jpg,.jpeg,.png,.webp`}
              className="sr-only"
              aria-label={`Choose a profile photograph for ${fullName}`}
              onChange={(event) => {
                chooseFile(event.target.files?.[0]);
              }}
            />

            {/* Choose or change photograph */}
            <button
              type="button"
              onClick={() => fileInput.current?.click()}
              disabled={busy || !configuration}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <ImagePlus className="h-4 w-4" />

              {photoUrl ? "Change photo" : "Choose photo"}
            </button>

            {/* Upload selected photograph */}
            {file && (
              <>
                <button
                  type="button"
                  onClick={() => void uploadPhoto()}
                  disabled={busy || !configuration}
                  className="inline-flex items-center gap-2 rounded-lg border border-blue-200 bg-white px-3 py-2 text-sm font-medium text-blue-700 transition hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <Upload className="h-4 w-4" />

                  {busy ? "Uploading..." : "Upload"}
                </button>

                {/* Cancel selection */}
                <button
                  type="button"
                  onClick={resetFileSelection}
                  disabled={busy}
                  aria-label="Cancel photo selection"
                  className="rounded-lg border border-slate-300 bg-white p-2 text-slate-600 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <X className="h-4 w-4" />
                </button>
              </>
            )}

            {/* Remove existing photograph */}
            {photoUrl && !file && (
              <button
                type="button"
                onClick={() => void deletePhoto()}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-lg border border-red-200 bg-white px-3 py-2 text-sm font-medium text-red-700 transition hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Trash2 className="h-4 w-4" />

                {busy ? "Removing..." : "Remove"}
              </button>
            )}

          </div>

          {/* Upload progress */}
          {progress !== null && (
            <div className="mt-3" aria-live="polite">

              <div
                className="h-2 overflow-hidden rounded-full bg-slate-200"
                role="progressbar"
                aria-valuenow={progress}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label="Photo upload progress"
              >
                <div
                  className="h-full rounded-full bg-blue-600 transition-[width]"
                  style={{
                    width: `${progress}%`,
                  }}
                />
              </div>

              <p className="mt-1 text-xs text-slate-500">
                {progress}% uploaded
              </p>

            </div>
          )}

        </div>
      </div>

      {/* Error message */}
      {error && (
        <p
          role="alert"
          className="mt-3 text-sm text-red-700"
        >
          {error}
        </p>
      )}

      {/* Success message */}
      {notice && (
        <p
          role="status"
          className="mt-3 text-sm text-emerald-700"
        >
          {notice}
        </p>
      )}

    </section>
  );
}