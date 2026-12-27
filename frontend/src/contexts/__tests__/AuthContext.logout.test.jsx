import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup, act } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import { MemoryRouter } from "react-router-dom";

const { mockApiGet, mockApiPost, mockClearDashboardCache, mockNavigate } = vi.hoisted(() => ({
  mockApiGet: vi.fn(),
  mockApiPost: vi.fn(),
  mockClearDashboardCache: vi.fn(),
  mockNavigate: vi.fn(),
}));

vi.mock("../../services/api", () => ({
  default: {
    get: mockApiGet,
    post: mockApiPost,
  },
}));

vi.mock("../../hooks/useDashboardData", () => ({
  clearDashboardCache: mockClearDashboardCache,
}));

vi.mock("../../utils/useAuthenticatedMedia", () => ({
  useAuthenticatedMediaUrl: () => ({ url: null, loading: false, error: null }),
}));

vi.mock("../ThemeProvider", () => ({
  useTheme: () => ({ theme: "dark", toggleTheme: vi.fn() }),
}));

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

import { AuthProvider, useAuth } from "../AuthContext";
import Navbar from "../../components/Navbar";
import TopProductBar from "../../components/layout/TopProductBar";

function createDeferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function seedSessionStorage() {
  localStorage.setItem("token", "synthetic-jwt-token-sec02");
  localStorage.setItem("coding:draft:two-sum", "def solve(): pass");
  localStorage.setItem("interview:draft:round-1", "my answer");
  localStorage.setItem("interview:completed:round-1", "true");
  localStorage.setItem("theme", "dark");
  localStorage.setItem("unrelated_pref", "keep-me");
}

function AuthConsumerHarness() {
  const { user, token, logout } = useAuth();
  return (
    <div>
      <span data-testid="auth-token">{token || "none"}</span>
      <span data-testid="auth-user">{user?.email || "none"}</span>
      <button type="button" onClick={() => logout()}>
        Trigger Logout
      </button>
    </div>
  );
}

describe("SEC-02 Frontend Logout Behavior", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
    seedSessionStorage();
    mockApiGet.mockImplementation((url) => {
      if (url === "/profile") {
        return Promise.resolve({
          data: {
            data: {
              user: { id: "user-123", name: "Test User", email: "test@example.com" },
            },
          },
        });
      }
      if (url === "/notifications") {
        return Promise.resolve({ data: { data: { notifications: [], unreadCount: 0 } } });
      }
      return Promise.resolve({ data: {} });
    });
    mockApiPost.mockResolvedValue({ data: { success: true } });
  });

  afterEach(() => {
    cleanup();
    localStorage.clear();
  });

  it("AuthContext.logout sends POST /auth/logout, clears token/drafts/cache, and preserves theme", async () => {
    render(
      <AuthProvider>
        <AuthConsumerHarness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("auth-user")).toHaveTextContent("test@example.com");
    });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Trigger Logout" }));
    });

    expect(mockApiPost).toHaveBeenCalledWith("/auth/logout");
    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("coding:draft:two-sum")).toBeNull();
    expect(localStorage.getItem("interview:draft:round-1")).toBeNull();
    expect(localStorage.getItem("interview:completed:round-1")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(localStorage.getItem("unrelated_pref")).toBe("keep-me");
    expect(mockClearDashboardCache).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("auth-token")).toHaveTextContent("none");
    expect(screen.getByTestId("auth-user")).toHaveTextContent("none");
  });

  it("AuthContext.logout clears local session state on HTTP 401 and network failure", async () => {
    mockApiPost.mockRejectedValueOnce({ response: { status: 401 } });

    const { unmount } = render(
      <AuthProvider>
        <AuthConsumerHarness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("auth-user")).toHaveTextContent("test@example.com");
    });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Trigger Logout" }));
    });

    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("coding:draft:two-sum")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(mockClearDashboardCache).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("auth-token")).toHaveTextContent("none");
    unmount();

    // Network unavailable error (no error.response)
    seedSessionStorage();
    mockClearDashboardCache.mockClear();
    mockApiPost.mockRejectedValueOnce(new Error("Network Error"));

    render(
      <AuthProvider>
        <AuthConsumerHarness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("auth-user")).toHaveTextContent("test@example.com");
    });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Trigger Logout" }));
    });

    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("interview:draft:round-1")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(mockClearDashboardCache).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("auth-token")).toHaveTextContent("none");
  });

  it("Navbar awaits POST /auth/logout before navigating to /login and handles failures", async () => {
    const deferred = createDeferred();
    mockApiPost.mockReturnValueOnce(deferred.promise);

    render(
      <MemoryRouter>
        <AuthProvider>
          <Navbar />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("TU")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("TU").closest("button"));
    fireEvent.click(screen.getByRole("button", { name: /Logout/i }));

    await waitFor(() => {
      expect(mockApiPost).toHaveBeenCalledWith("/auth/logout");
    });
    expect(mockNavigate).not.toHaveBeenCalled();

    await act(async () => {
      deferred.resolve({ data: { success: true } });
    });

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/login");
    });
    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(mockClearDashboardCache).toHaveBeenCalled();
  });

  it("Navbar navigates to /login and clears state even when logout API fails with 401", async () => {
    const deferred = createDeferred();
    mockApiPost.mockReturnValueOnce(deferred.promise);

    render(
      <MemoryRouter>
        <AuthProvider>
          <Navbar />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("TU")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("TU").closest("button"));
    fireEvent.click(screen.getByRole("button", { name: /Logout/i }));

    expect(mockNavigate).not.toHaveBeenCalled();

    await act(async () => {
      deferred.reject({ response: { status: 401 } });
    });

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/login");
    });
    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("coding:draft:two-sum")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(mockClearDashboardCache).toHaveBeenCalled();
  });

  it("TopProductBar awaits POST /auth/logout before navigating to /login and handles network failures", async () => {
    const deferred = createDeferred();
    mockApiPost.mockReturnValueOnce(deferred.promise);

    const { unmount } = render(
      <MemoryRouter>
        <AuthProvider>
          <TopProductBar />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "User profile menu" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "User profile menu" }));
    fireEvent.click(screen.getByRole("button", { name: /Sign Out/i }));

    await waitFor(() => {
      expect(mockApiPost).toHaveBeenCalledWith("/auth/logout");
    });
    expect(mockNavigate).not.toHaveBeenCalled();

    await act(async () => {
      deferred.resolve({ data: { success: true } });
    });

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/login");
    });
    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(mockClearDashboardCache).toHaveBeenCalled();
    unmount();

    // Network failure case on TopProductBar
    seedSessionStorage();
    mockNavigate.mockClear();
    mockClearDashboardCache.mockClear();
    const failedDeferred = createDeferred();
    mockApiPost.mockReturnValueOnce(failedDeferred.promise);

    render(
      <MemoryRouter>
        <AuthProvider>
          <TopProductBar />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "User profile menu" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "User profile menu" }));
    fireEvent.click(screen.getByRole("button", { name: /Sign Out/i }));

    expect(mockNavigate).not.toHaveBeenCalled();

    await act(async () => {
      failedDeferred.reject(new Error("Network Error"));
    });

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/login");
    });
    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("interview:completed:round-1")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(mockClearDashboardCache).toHaveBeenCalled();
  });
});
