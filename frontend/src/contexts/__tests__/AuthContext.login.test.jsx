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

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

import { AuthProvider, useAuth } from "../AuthContext";
import Login from "../../pages/Login";

function createDeferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function AuthStatusHarness() {
  const { user, token, authLoading, isAuthenticated, login, logout } = useAuth();
  return (
    <div>
      <span data-testid="loading">{String(authLoading)}</span>
      <span data-testid="authenticated">{String(isAuthenticated)}</span>
      <span data-testid="token">{token || "none"}</span>
      <span data-testid="user-email">{user?.email || "none"}</span>
      <button
        type="button"
        onClick={() =>
          login({
            token: "synthetic-login-token",
            user: { id: "user-1", email: "alice@example.com", name: "Alice" },
          })
        }
      >
        Trigger Login
      </button>
      <button type="button" onClick={logout}>
        Trigger Logout
      </button>
    </div>
  );
}

describe("AuthContext session initialization and login flows", () => {
  beforeEach(() => {
    mockApiGet.mockReset();
    mockApiPost.mockReset();
    mockClearDashboardCache.mockReset();
    mockNavigate.mockReset();
    localStorage.clear();
    vi.spyOn(console, "warn").mockImplementation(() => {});
  });

  afterEach(() => {
    cleanup();
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("initializes as unauthenticated with authLoading=false when no token is stored", async () => {
    render(
      <AuthProvider>
        <AuthStatusHarness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false");
    });

    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
    expect(screen.getByTestId("token")).toHaveTextContent("none");
    expect(screen.getByTestId("user-email")).toHaveTextContent("none");
    expect(mockApiGet).not.toHaveBeenCalled();
  });

  it("bootstraps an existing stored token by fetching /profile and transitions loading -> authenticated", async () => {
    localStorage.setItem("token", "synthetic-persisted-token");
    const deferred = createDeferred();
    mockApiGet.mockReturnValueOnce(deferred.promise);

    render(
      <AuthProvider>
        <AuthStatusHarness />
      </AuthProvider>
    );

    expect(screen.getByTestId("loading")).toHaveTextContent("true");
    expect(mockApiGet).toHaveBeenCalledWith("/profile");

    await act(async () => {
      deferred.resolve({
        data: { data: { user: { id: "user-1", email: "alice@example.com" } } },
      });
      await deferred.promise;
    });

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false");
    });
    expect(screen.getByTestId("authenticated")).toHaveTextContent("true");
    expect(screen.getByTestId("token")).toHaveTextContent("synthetic-persisted-token");
    expect(screen.getByTestId("user-email")).toHaveTextContent("alice@example.com");
  });

  it("clears stored token when /profile bootstrap fails with 401, and retains token on network error", async () => {
    localStorage.setItem("token", "synthetic-bad-token");
    mockApiGet.mockRejectedValueOnce({ response: { status: 401 }, message: "Unauthorized" });

    const { unmount } = render(
      <AuthProvider>
        <AuthStatusHarness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false");
    });
    expect(localStorage.getItem("token")).toBeNull();
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
    unmount();

    localStorage.setItem("token", "synthetic-offline-token");
    mockApiGet.mockRejectedValueOnce({ message: "Network Error" });

    render(
      <AuthProvider>
        <AuthStatusHarness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false");
    });
    expect(localStorage.getItem("token")).toBe("synthetic-offline-token");
    expect(screen.getByTestId("token")).toHaveTextContent("synthetic-offline-token");
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
  });

  it("handles successful Login submission, stores token/user, and navigates to /dashboard", async () => {
    const deferred = createDeferred();
    mockApiPost.mockReturnValueOnce(deferred.promise);
    mockApiGet.mockResolvedValue({
      data: { data: { user: { id: "user-1", email: "alice@example.com", name: "Alice" } } },
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <Login />
        </AuthProvider>
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/Email/i), {
      target: { value: "  Alice@Example.com " },
    });
    fireEvent.change(screen.getByPlaceholderText("••••••••"), {
      target: { value: "synthetic-pass-123" },
    });

    fireEvent.submit(screen.getByLabelText(/Email/i).closest("form"));

    expect(mockApiPost).toHaveBeenCalledWith("/auth/login", {
      email: "alice@example.com",
      password: "synthetic-pass-123",
    });

    await act(async () => {
      deferred.resolve({
        data: {
          data: {
            token: "synthetic-session-jwt",
            user: { id: "user-1", email: "alice@example.com", name: "Alice" },
          },
        },
      });
      await deferred.promise;
    });

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/dashboard");
    });
    expect(localStorage.getItem("token")).toBe("synthetic-session-jwt");
  });

  it("displays API error message and does not store token on failed Login submission", async () => {
    mockApiPost.mockRejectedValueOnce({
      response: { status: 401, data: { detail: "Invalid email or password" } },
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <Login />
        </AuthProvider>
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/Email/i), {
      target: { value: "alice@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("••••••••"), {
      target: { value: "wrong-password" },
    });
    fireEvent.submit(screen.getByLabelText(/Email/i).closest("form"));

    expect(await screen.findByText("Invalid email or password")).toBeInTheDocument();
    expect(localStorage.getItem("token")).toBeNull();
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it("clears session state on logout and on auth:unauthorized window event", async () => {
    mockApiGet.mockResolvedValue({
      data: { data: { user: { id: "user-1", email: "alice@example.com" } } },
    });
    mockApiPost.mockResolvedValueOnce({ data: { success: true } });

    render(
      <AuthProvider>
        <AuthStatusHarness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false");
    });

    fireEvent.click(screen.getByRole("button", { name: "Trigger Login" }));
    expect(screen.getByTestId("authenticated")).toHaveTextContent("true");

    localStorage.setItem("coding:draft:1", "code");
    localStorage.setItem("theme", "dark");

    fireEvent.click(screen.getByRole("button", { name: "Trigger Logout" }));

    await waitFor(() => {
      expect(localStorage.getItem("token")).toBeNull();
    });
    expect(mockApiPost).toHaveBeenCalledWith("/auth/logout");
    expect(localStorage.getItem("coding:draft:1")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
    expect(mockClearDashboardCache).toHaveBeenCalled();
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");

    // Also verify auth:unauthorized event cleanup
    fireEvent.click(screen.getByRole("button", { name: "Trigger Login" }));
    localStorage.setItem("interview:draft:2", "notes");

    act(() => {
      window.dispatchEvent(new CustomEvent("auth:unauthorized"));
    });

    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("interview:draft:2")).toBeNull();
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
  });
});
