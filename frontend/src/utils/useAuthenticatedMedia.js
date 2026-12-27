import { useEffect, useState } from "react";
import API from "../services/api";

const MEDIA_PATH_REGEX =
  /^(?:https?:\/\/[^/]+)?\/(?:api\/)?(?:uploads|profile\/media)\/(photos|resumes)\/([^/?#]+)$/i;

/**
 * Resolve a stored media reference into either an authenticated API path
 * (sending Authorization: Bearer via Axios, never in URLs) or an external URL.
 */
export function resolveMediaRequest(rawUrl) {
  if (typeof rawUrl !== "string") return null;
  const trimmed = rawUrl.trim();
  if (!trimmed || trimmed.includes("default-avatar")) return null;

  const match = trimmed.match(MEDIA_PATH_REGEX);
  if (match) {
    const category = match[1].toLowerCase();
    const filename = match[2];
    return {
      type: "authenticated",
      apiPath: `/profile/media/${category}/${filename}`,
    };
  }

  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return { type: "external", url: trimmed };
  }

  return null;
}

/**
 * React hook that fetches private media via Axios blob (with Bearer header)
 * and revokes created Object URLs on change or unmount.
 */
export function useAuthenticatedMediaUrl(rawUrl) {
  const [url, setUrl] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    const resolved = resolveMediaRequest(rawUrl);
    if (!resolved) {
      setUrl(null);
      setLoading(false);
      setError(null);
      return undefined;
    }

    if (resolved.type === "external") {
      setUrl(resolved.url);
      setLoading(false);
      setError(null);
      return undefined;
    }

    let active = true;
    let createdObjectUrl = null;
    const controller = new AbortController();

    setLoading(true);
    setError(null);
    setUrl(null);

    API.get(resolved.apiPath, {
      responseType: "blob",
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) return;
        createdObjectUrl = URL.createObjectURL(res.data);
        setUrl(createdObjectUrl);
        setError(null);
      })
      .catch((err) => {
        if (!active || err?.name === "CanceledError" || err?.code === "ERR_CANCELED") {
          return;
        }
        setUrl(null);
        setError(err?.response?.data?.detail?.message || err?.message || "Failed to load media");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
      if (createdObjectUrl) {
        URL.revokeObjectURL(createdObjectUrl);
      }
    };
  }, [rawUrl]);

  return { url, loading, error };
}

/**
 * Download or preview private user media using an authenticated Axios blob request.
 */
export async function downloadAuthenticatedMedia(rawUrl, filename = "resume.pdf", { preview = false } = {}) {
  const resolved = resolveMediaRequest(rawUrl);
  if (!resolved) {
    throw new Error("Invalid media reference.");
  }

  if (resolved.type === "external") {
    window.open(resolved.url, "_blank", "noopener,noreferrer");
    return;
  }

  const reqPath = preview ? resolved.apiPath : `${resolved.apiPath}?download=1`;
  const res = await API.get(reqPath, { responseType: "blob" });
  const blobUrl = URL.createObjectURL(res.data);

  try {
    if (preview) {
      window.open(blobUrl, "_blank", "noopener,noreferrer");
    } else {
      const link = document.createElement("a");
      link.href = blobUrl;
      link.setAttribute("download", filename || "resume.pdf");
      document.body.appendChild(link);
      link.click();
      link.remove();
    }
  } finally {
    setTimeout(() => URL.revokeObjectURL(blobUrl), 5000);
  }
}
