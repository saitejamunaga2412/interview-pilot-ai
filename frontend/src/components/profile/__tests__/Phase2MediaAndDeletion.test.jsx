import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import { MemoryRouter } from "react-router-dom";

const { mockApiGet, mockApiDelete, mockNavigate, mockLogout, mockUseAuth } = vi.hoisted(() => ({
  mockApiGet: vi.fn(),
  mockApiDelete: vi.fn(),
  mockNavigate: vi.fn(),
  mockLogout: vi.fn(),
  mockUseAuth: vi.fn(),
}));

vi.mock("../../../services/api", () => ({
  default: {
    get: mockApiGet,
    delete: mockApiDelete,
    post: vi.fn(),
  },
}));

vi.mock("../../../hooks/useAuth", () => ({
  useAuth: mockUseAuth,
}));

vi.mock("../../../contexts/ThemeProvider", () => ({
  useTheme: () => ({ theme: "dark", setTheme: vi.fn(), toggleTheme: vi.fn() }),
}));

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

import ProfileHeader from "../ProfileHeader";
import ResumeUpload from "../ResumeUpload";
import Navbar from "../../Navbar";
import Settings from "../../../pages/profile/Settings";

describe("Phase 2 Media Privacy & Account Deletion Components", () => {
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
    vi.spyOn(URL, "createObjectURL").mockImplementation(
      () => `blob:http://localhost/component-media-${++objUrlSeq}`
    );
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    mockUseAuth.mockReturnValue({
      user: {
        id: "user-1",
        name: "Alice Candidate",
        email: "alice@example.com",
        profilePhoto: "/api/profile/media/photos/user-1_avatar.png",
        career: { targetRole: "Backend Engineer" },
      },
      logout: mockLogout,
      refreshProfile: vi.fn(),
      fetchProfile: vi.fn(),
    });

    mockApiGet.mockImplementation((url) => {
      if (url.startsWith("/profile/media/")) {
        return Promise.resolve({ data: new Blob(["img-bytes"], { type: "image/png" }) });
      }
      if (url === "/notifications") {
        return Promise.resolve({ data: { data: { notifications: [], unreadCount: 0 } } });
      }
      return Promise.resolve({ data: {} });
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("ProfileHeader and Navbar render authenticated blob avatars without tokens in src", async () => {
    render(
      <MemoryRouter>
        <ProfileHeader
          user={{
            name: "Alice Candidate",
            profilePhoto: "/uploads/photos/user-1_avatar.png",
            career: { targetRole: "Backend Engineer" },
          }}
        />
        <Navbar />
      </MemoryRouter>
    );

    await waitFor(() => {
      const imgs = screen.getAllByRole("img");
      expect(imgs.length).toBe(2);
      imgs.forEach((img) => {
        expect(img.getAttribute("src")).toMatch(/^blob:http:\/\/localhost\/component-media-/);
        expect(img.getAttribute("src")).not.toMatch(/token=|bearer/i);
      });
    });

    expect(mockApiGet).toHaveBeenCalledWith("/profile/media/photos/user-1_avatar.png", {
      responseType: "blob",
      signal: expect.any(AbortSignal),
    });
  });

  it("ProfileHeader and Navbar render fallback UI when authenticated media fetch fails", async () => {
    mockApiGet.mockImplementation((url) => {
      if (url.startsWith("/profile/media/")) {
        return Promise.reject({ response: { status: 403 } });
      }
      return Promise.resolve({ data: { data: { notifications: [], unreadCount: 0 } } });
    });

    render(
      <MemoryRouter>
        <ProfileHeader
          user={{
            name: "Alice Candidate",
            profilePhoto: "/api/profile/media/photos/forbidden.png",
          }}
        />
        <Navbar />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.queryByRole("img")).not.toBeInTheDocument();
    });
    // Navbar initials fallback visible
    expect(screen.getByText("AC")).toBeInTheDocument();
  });

  it("ResumeUpload handles authenticated download, loading state, and error display", async () => {
    let resolveDownload;
    const downloadPromise = new Promise((res) => {
      resolveDownload = res;
    });
    mockApiGet.mockReturnValueOnce(downloadPromise);

    render(
      <ResumeUpload
        currentResumeUrl="/api/profile/media/resumes/user-1_resume.pdf"
      />
    );

    const downloadBtn = screen.getByTestId("resume-download-link");
    expect(downloadBtn).toHaveTextContent("View / Download Resume");

    fireEvent.click(downloadBtn);
    await waitFor(() => {
      expect(downloadBtn).toBeDisabled();
      expect(downloadBtn).toHaveTextContent("Downloading...");
    });
    expect(mockApiGet).toHaveBeenCalledWith("/profile/media/resumes/user-1_resume.pdf?download=1", {
      responseType: "blob",
    });

    resolveDownload({ data: new Blob(["%PDF-1.4"], { type: "application/pdf" }) });
    await waitFor(() => {
      expect(downloadBtn).not.toBeDisabled();
      expect(downloadBtn).toHaveTextContent("View / Download Resume");
    });

    // Error state on failed authenticated resume download
    mockApiGet.mockRejectedValueOnce({
      response: { data: { detail: { message: "Resume access denied" } } },
    });
    fireEvent.click(downloadBtn);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Resume access denied");
    });
  });

  it("Settings account-deletion confirmation flow calls DELETE /profile and handles API errors", async () => {
    mockApiDelete.mockResolvedValueOnce({ data: { success: true } });

    const { unmount } = render(
      <MemoryRouter>
        <Settings />
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole("button", { name: "Delete My Account" }));
    const confirmBtn = screen.getByRole("button", { name: "Permanently Delete Account" });
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(screen.getByPlaceholderText("Type DELETE to confirm"), {
      target: { value: "DELETE" },
    });
    expect(confirmBtn).not.toBeDisabled();

    fireEvent.click(confirmBtn);
    await waitFor(() => {
      expect(mockApiDelete).toHaveBeenCalledWith("/profile");
      expect(mockLogout).toHaveBeenCalledTimes(1);
      expect(mockNavigate).toHaveBeenCalledWith("/landing");
    });
    unmount();

    // Error handling when DELETE /profile fails
    mockApiDelete.mockRejectedValueOnce({
      response: { data: { message: "Deletion temporarily blocked" } },
    });
    render(
      <MemoryRouter>
        <Settings />
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole("button", { name: "Delete My Account" }));
    fireEvent.change(screen.getByPlaceholderText("Type DELETE to confirm"), {
      target: { value: "DELETE" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Permanently Delete Account" }));

    await waitFor(() => {
      expect(screen.getByText("Deletion temporarily blocked")).toBeInTheDocument();
    });
  });
});
