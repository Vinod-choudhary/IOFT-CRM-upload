import { isAxiosError } from "axios";

interface ApiErrorBody {
  detail?: string | Array<{ msg?: string }>;
}

export function getApiErrorMessage(
  error: unknown,
  fallback: string,
): string {
  if (!isAxiosError<ApiErrorBody>(error)) return fallback;

  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg).filter(Boolean).join(", ") || fallback;
  }

  return fallback;
}
