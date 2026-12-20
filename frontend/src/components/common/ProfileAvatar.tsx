import { useEffect, useState } from "react";
import api from "../../services/api";

type AvatarSize = "xs" | "sm" | "md" | "lg" | "xl";

interface ProfileAvatarProps {
  fullName: string;
  photoUrl?: string | null;
  size?: AvatarSize;
  className?: string;
}

interface PhotoCacheEntry {
  promise: Promise<string>;
  objectUrl?: string;
  users: number;
  lastUsed: number;
}

const MAX_CACHED_PHOTOS = 64;
const photoCache = new Map<string, PhotoCacheEntry>();

const sizeClasses: Record<AvatarSize, string> = {
  xs: "h-7 w-7 text-[10px]",
  sm: "h-9 w-9 text-xs",
  md: "h-12 w-12 text-sm",
  lg: "h-20 w-20 text-2xl",
  xl: "h-28 w-28 text-3xl",
};

function revokeEntry(url: string, entry: PhotoCacheEntry) {
  if (entry.objectUrl) {
    URL.revokeObjectURL(entry.objectUrl);
  }
  photoCache.delete(url);
}

function evictUnusedPhotos() {
  if (photoCache.size <= MAX_CACHED_PHOTOS) return;

  const unused = [...photoCache.entries()]
    .filter(([, entry]) => entry.users === 0 && entry.objectUrl)
    .sort((a, b) => a[1].lastUsed - b[1].lastUsed);

  while (photoCache.size > MAX_CACHED_PHOTOS && unused.length) {
    const [url, entry] = unused.shift()!;
    revokeEntry(url, entry);
  }
}

function acquirePhoto(
  url: string,
): Promise<{ src: string; release: () => void }> {
  let entry = photoCache.get(url);

  if (!entry) {
    const created: PhotoCacheEntry = {
      promise: Promise.resolve(""),
      users: 0,
      lastUsed: Date.now(),
    };

    created.promise = api
      .get<Blob>(url, { responseType: "blob" })
      .then(({ data }) => {
        const objectUrl = URL.createObjectURL(data);
        created.objectUrl = objectUrl;
        created.lastUsed = Date.now();
        return objectUrl;
      })
      .catch((error: unknown) => {
        if (photoCache.get(url) === created) {
          photoCache.delete(url);
        }
        throw error;
      });

    photoCache.set(url, created);
    entry = created;
  }

  entry.users += 1;
  entry.lastUsed = Date.now();

  let released = false;

  const release = () => {
    if (released) return;

    released = true;
    entry!.users = Math.max(0, entry!.users - 1);
    entry!.lastUsed = Date.now();

    evictUnusedPhotos();
  };

  return entry.promise
    .then((src) => ({ src, release }))
    .catch((error: unknown) => {
      release();
      throw error;
    });
}

if (typeof window !== "undefined") {
  window.addEventListener("pagehide", () => {
    for (const [url, entry] of photoCache) {
      revokeEntry(url, entry);
    }
  });
}

function initials(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean);

  if (!parts.length) return "U";

  return parts.length === 1
    ? parts[0].slice(0, 2).toUpperCase()
    : `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export default function ProfileAvatar({
  fullName,
  photoUrl,
  size = "md",
  className = "",
}: ProfileAvatarProps) {
  const [loadedPhoto, setLoadedPhoto] = useState<{
    source: string;
    src: string;
  } | null>(null);

  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!photoUrl || photoUrl.startsWith("blob:") || failedUrl === photoUrl) {
      return;
    }

    let active = true;
    let releasePhoto: (() => void) | null = null;

    void acquirePhoto(photoUrl)
      .then(({ src, release }) => {
        releasePhoto = release;

        if (active) {
          setLoadedPhoto({ source: photoUrl, src });
        } else {
          release();
        }
      })
      .catch(() => {
        if (active) {
          setFailedUrl(photoUrl);
        }
      });

    return () => {
      active = false;
      releasePhoto?.();
    };
  }, [photoUrl, failedUrl]);

  const classNames = `relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-blue-100 font-semibold text-blue-700 ${sizeClasses[size]} ${className}`;

  const displayedImageUrl =
    photoUrl?.startsWith("blob:")
      ? photoUrl
      : photoUrl === failedUrl
        ? null
        : loadedPhoto?.source === photoUrl
          ? loadedPhoto?.src ?? null
          : null;

  return displayedImageUrl ? (
    <img
      src={displayedImageUrl}
      alt={`${fullName}'s profile photograph`}
      className={`${classNames} object-cover`}
      onError={() => setFailedUrl(photoUrl ?? null)}
    />
  ) : (
    <span
      className={classNames}
      role="img"
      aria-label={`${fullName} initials`}
      aria-busy={Boolean(photoUrl && !failedUrl && !displayedImageUrl)}
    >
      {photoUrl && !failedUrl && !displayedImageUrl ? (
        <span className="absolute inset-0 animate-pulse bg-blue-100" />
      ) : (
        initials(fullName)
      )}
    </span>
  );
}