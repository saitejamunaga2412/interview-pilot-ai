import React from "react";
import fs from "node:fs";
import path from "node:path";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import { MemoryRouter } from "react-router-dom";

const { mockApiGet } = vi.hoisted(() => ({
  mockApiGet: vi.fn(),
}));

vi.mock("../../../services/api", () => ({
  default: {
    get: mockApiGet,
  },
}));

import ProfileHeader from "../ProfileHeader";

describe("ProfileHeader React Avatar Fallback (FIX-04)", () => {
  let objUrlSeq = 0;

  beforeEach(() => {
    vi.clearAllMocks();
    objUrlSeq = 0;
    if (!URL.createObjectURL) {
      URL.createObjectURL = () => "blob:init";
    }
    if (!URL.revokeObjectURL) {
      URL.revokeObjectURL = () => { };
    }
    vi.spyOn(URL, "createObjectURL").mockImplementation(
      () => `blob:http://localhost/avatar-${++objUrlSeq}`
    );
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => { });
    mockApiGet.mockResolvedValue({
      data: new Blob(["png-bytes"], { type: "image/png" }),
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders authenticated profile image, falls back to FiUser on error, and resets when profilePhotoUrl changes", async () => {
    const { rerender } = render(
      <MemoryRouter>
        <ProfileHeader
          user={{
            name: "Alice Candidate",
            profilePhoto: "/api/profile/media/photos/alice_1.png",
          }}
        />
      </MemoryRouter>
    );

    const img = await waitFor(() => screen.getByRole("img", { name: "Alice Candidate" }));
    expect(img).toHaveAttribute("src", "blob:http://localhost/avatar-1");
    expect(screen.queryByTestId("profile-avatar-fallback")).not.toBeInTheDocument();

    // Simulate broken image load -> React state switches to FiUser fallback without DOM innerHTML mutation
    fireEvent.error(img);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByTestId("profile-avatar-fallback")).toBeInTheDocument();

    // Changing profilePhotoUrl resets imgError and renders the new authenticated image
    rerender(
      <MemoryRouter>
        <ProfileHeader
          user={{
            name: "Alice Candidate",
            profilePhoto: "/api/profile/media/photos/alice_2.png",
          }}
        />
      </MemoryRouter>
    );

    const newImg = await waitFor(() => screen.getByRole("img", { name: "Alice Candidate" }));
    expect(newImg).toHaveAttribute("src", "blob:http://localhost/avatar-2");
    expect(screen.queryByTestId("profile-avatar-fallback")).not.toBeInTheDocument();
  });

  it("does not use direct innerHTML or parentNode DOM manipulation", () => {
    const src = fs.readFileSync(
      path.resolve(process.cwd(), "src/components/profile/ProfileHeader.jsx"),
      "utf-8"
    );
    expect(src).not.toContain("innerHTML");
    expect(src).not.toContain("parentNode");
  });
});

