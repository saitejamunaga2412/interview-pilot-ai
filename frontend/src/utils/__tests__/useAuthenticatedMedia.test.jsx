import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor, cleanup, act } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

const { mockApiGet } = vi.hoisted(() => ({
  mockApiGet: vi.fn(),
}));

vi.mock("../../services/api", () => ({
  default: {
    get: mockApiGet,
  },
}));

import {
  resolveMediaRequest,
  useAuthenticatedMediaUrl,
  downloadAuthenticatedMedia,
} from "../useAuthenticatedMedia";

function createDeferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function MediaHookHarness({ rawUrl }) {
  const { url, loading, error } = useAuthenticatedMediaUrl(rawUrl);
  return (
    <div>
      <span data-testid="media-url">{url || "none"}</span>
      <span data-testid="media-loading">{String(loading)}</span>
      <span data-testid="media-error">{error || "none"}</span>
    </div>
  );
}

describe("useAuthenticatedMedia (FILE-02)", () => {
  let createObjectUrlSpy;
  let revokeObjectUrlSpy;
  let windowOpenSpy;
  let objUrlSeq = 0;

  beforeEach(() => {
    vi.clearAllMocks();
    objUrlSeq = 0;
    if (!URL.createObjectURL) {
      URL.createObjectURL = () => "blob:init";
    }
    if (!URL.revokeObjectURL) {
      URL.revokeObjectURL = () => {};
    }
    createObjectUrlSpy = vi
      .spyOn(URL, "createObjectURL")
      .mockImplementation(() => `blob:http://localhost/media-${++objUrlSeq}`);
    revokeObjectUrlSpy = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
    windowOpenSpy = vi.spyOn(window, "open").mockImplementation(() => null);
  });

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("normalizes legacy /uploads, /api/profile/media, external HTTPS, and default-avatar URLs without tokens", () => {
    expect(resolveMediaRequest("/uploads/photos/user1_avatar.png")).toEqual({
      type: "authenticated",
      apiPath: "/profile/media/photos/user1_avatar.png",
    });
    expect(resolveMediaRequest("/uploads/resumes/user1_cv.pdf")).toEqual({
      type: "authenticated",
      apiPath: "/profile/media/resumes/user1_cv.pdf",
    });
    expect(resolveMediaRequest("/api/profile/media/photos/user1_avatar.png")).toEqual({
      type: "authenticated",
      apiPath: "/profile/media/photos/user1_avatar.png",
    });
    expect(resolveMediaRequest("https://lh3.googleusercontent.com/a/avatar.jpg")).toEqual({
      type: "external",
      url: "https://lh3.googleusercontent.com/a/avatar.jpg",
    });
    expect(resolveMediaRequest("/uploads/photos/default-avatar.png")).toBeNull();
    expect(resolveMediaRequest("")).toBeNull();
  });

  it("passes external HTTPS avatar URLs through without Axios blob fetch", async () => {
    const extUrl = "https://lh3.googleusercontent.com/a/external-avatar.png";
    render(<MediaHookHarness rawUrl={extUrl} />);

    await waitFor(() => {
      expect(screen.getByTestId("media-url")).toHaveTextContent(extUrl);
    });
    expect(mockApiGet).not.toHaveBeenCalled();
    expect(createObjectUrlSpy).not.toHaveBeenCalled();
  });

  it("fetches authenticated blob, creates/revokes Object URLs on source change and unmount, and never puts tokens in URLs", async () => {
    const fakeBlob1 = new Blob(["png-1"], { type: "image/png" });
    const fakeBlob2 = new Blob(["png-2"], { type: "image/png" });
    mockApiGet
      .mockResolvedValueOnce({ data: fakeBlob1 })
      .mockResolvedValueOnce({ data: fakeBlob2 });

    const { rerender, unmount } = render(
      <MediaHookHarness rawUrl="/uploads/photos/u1_first.png" />
    );

    await waitFor(() => {
      expect(screen.getByTestId("media-url")).toHaveTextContent(
        "blob:http://localhost/media-1"
      );
    });

    const [firstPath, firstOpts] = mockApiGet.mock.calls[0];
    expect(firstPath).toBe("/profile/media/photos/u1_first.png");
    expect(firstPath).not.toMatch(/token=|bearer/i);
    expect(firstOpts.responseType).toBe("blob");
    expect(firstOpts.signal).toBeInstanceOf(AbortSignal);

    rerender(<MediaHookHarness rawUrl="/api/profile/media/photos/u1_second.png" />);

    await waitFor(() => {
      expect(screen.getByTestId("media-url")).toHaveTextContent(
        "blob:http://localhost/media-2"
      );
    });
    expect(revokeObjectUrlSpy).toHaveBeenCalledWith("blob:http://localhost/media-1");

    unmount();
    expect(revokeObjectUrlSpy).toHaveBeenCalledWith("blob:http://localhost/media-2");
  });

  it("aborts in-flight requests on unmount/change, ignores stale responses, and clears private media on error", async () => {
    const deferredSlow = createDeferred();
    const deferredFast = createDeferred();
    mockApiGet
      .mockReturnValueOnce(deferredSlow.promise)
      .mockReturnValueOnce(deferredFast.promise);

    const { rerender } = render(
      <MediaHookHarness rawUrl="/api/profile/media/photos/user_old.png" />
    );

    const firstSignal = mockApiGet.mock.calls[0][1].signal;
    expect(firstSignal.aborted).toBe(false);

    rerender(<MediaHookHarness rawUrl="/api/profile/media/photos/user_new.png" />);
    expect(firstSignal.aborted).toBe(true);

    // Resolve the second request first
    await act(async () => {
      deferredFast.resolve({ data: new Blob(["new"], { type: "image/png" }) });
    });
    await waitFor(() => {
      expect(screen.getByTestId("media-url")).toHaveTextContent(
        "blob:http://localhost/media-1"
      );
    });

    // Stale first response settles later -> must NOT overwrite current media
    await act(async () => {
      deferredSlow.resolve({ data: new Blob(["stale"], { type: "image/png" }) });
    });
    expect(screen.getByTestId("media-url")).toHaveTextContent(
      "blob:http://localhost/media-1"
    );
    expect(createObjectUrlSpy).toHaveBeenCalledTimes(1);

    // Subsequent failed request (e.g. 403) must clear previously displayed private media
    mockApiGet.mockRejectedValueOnce({
      response: { status: 403, data: { detail: { message: "Forbidden media access" } } },
    });
    rerender(<MediaHookHarness rawUrl="/api/profile/media/photos/other_user.png" />);

    await waitFor(() => {
      expect(screen.getByTestId("media-url")).toHaveTextContent("none");
      expect(screen.getByTestId("media-error")).toHaveTextContent("Forbidden media access");
    });
  });

  it("supports authenticated resume download and preview without token leakage in URLs or links", async () => {
    vi.useFakeTimers();
    const pdfBlob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
    mockApiGet.mockResolvedValue({ data: pdfBlob });

    const clickSpy = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => {});

    // Download mode (?download=1 + <a download> click)
    await downloadAuthenticatedMedia("/uploads/resumes/user1_cv.pdf", "user1_cv.pdf");
    expect(mockApiGet).toHaveBeenCalledWith("/profile/media/resumes/user1_cv.pdf?download=1", {
      responseType: "blob",
    });
    expect(clickSpy).toHaveBeenCalledTimes(1);

    // Preview mode (window.open on blob: URL without token)
    await downloadAuthenticatedMedia("/api/profile/media/resumes/user1_cv.pdf", "user1_cv.pdf", {
      preview: true,
    });
    expect(mockApiGet).toHaveBeenLastCalledWith("/profile/media/resumes/user1_cv.pdf", {
      responseType: "blob",
    });
    expect(windowOpenSpy).toHaveBeenCalledWith(
      "blob:http://localhost/media-2",
      "_blank",
      "noopener,noreferrer"
    );

    vi.advanceTimersByTime(5000);
    expect(revokeObjectUrlSpy).toHaveBeenCalledWith("blob:http://localhost/media-1");
    expect(revokeObjectUrlSpy).toHaveBeenCalledWith("blob:http://localhost/media-2");
  });
});
