import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import API from "../api";

function makeResponseError(status, url, extra = {}) {
  const err = new Error(`HTTP ${status}`);
  err.config = { url };
  err.response = { status, data: extra };
  return err;
}

describe("API Axios service interceptors", () => {
  let originalAdapter;
  let warnSpy;
  let errorSpy;

  beforeEach(() => {
    originalAdapter = API.defaults.adapter;
    localStorage.clear();
    warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
    errorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    API.defaults.adapter = originalAdapter;
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("attaches Bearer token from localStorage and omits it when absent", async () => {
    const capturedHeaders = [];
    API.defaults.adapter = async (config) => {
      capturedHeaders.push(config.headers?.Authorization);
      return { status: 200, data: { success: true }, headers: {}, config };
    };

    await API.get("/profile");
    localStorage.setItem("token", "synthetic-jwt-123");
    await API.get("/profile");

    expect(capturedHeaders[0]).toBeUndefined();
    expect(capturedHeaders[1]).toBe("Bearer synthetic-jwt-123");
  });

  it("clears token and dispatches auth:unauthorized once on non-auth 401 until a 200 resets it", async () => {
    const onUnauthorized = vi.fn();
    window.addEventListener("auth:unauthorized", onUnauthorized);
    localStorage.setItem("token", "synthetic-expired-jwt");

    API.defaults.adapter = async (config) => {
      throw makeResponseError(401, config.url);
    };

    await expect(API.get("/profile")).rejects.toThrow("HTTP 401");
    expect(localStorage.getItem("token")).toBeNull();
    expect(onUnauthorized).toHaveBeenCalledTimes(1);

    // Second consecutive 401 should be deduplicated while flag is latched
    localStorage.setItem("token", "synthetic-second-jwt");
    await expect(API.get("/dashboard/stats")).rejects.toThrow("HTTP 401");
    expect(onUnauthorized).toHaveBeenCalledTimes(1);

    // A successful 200 response resets the deduplication flag
    API.defaults.adapter = async (config) => ({
      status: 200,
      data: { success: true },
      headers: {},
      config,
    });
    await API.get("/health");

    API.defaults.adapter = async (config) => {
      throw makeResponseError(401, config.url);
    };
    await expect(API.get("/profile")).rejects.toThrow("HTTP 401");
    expect(onUnauthorized).toHaveBeenCalledTimes(2);
    expect(warnSpy).toHaveBeenCalled();

    window.removeEventListener("auth:unauthorized", onUnauthorized);
  });

  it("does not clear token or dispatch auth:unauthorized on 401 from auth routes", async () => {
    const onUnauthorized = vi.fn();
    window.addEventListener("auth:unauthorized", onUnauthorized);

    const authUrls = [
      "/auth/login",
      "/auth/register",
      "/auth/forgot-password",
      "/auth/reset-password",
      "/auth/logout",
    ];

    API.defaults.adapter = async (config) => {
      throw makeResponseError(401, config.url);
    };

    for (const url of authUrls) {
      localStorage.setItem("token", "synthetic-kept-token");
      await expect(API.post(url, {})).rejects.toThrow("HTTP 401");
      expect(localStorage.getItem("token")).toBe("synthetic-kept-token");
    }

    expect(onUnauthorized).not.toHaveBeenCalled();
    window.removeEventListener("auth:unauthorized", onUnauthorized);
  });

  it("dispatches api:error for 403 forbidden, 429 rate_limit, and 500 server_error", async () => {
    const events = [];
    const listener = (e) => events.push(e.detail);
    window.addEventListener("api:error", listener);

    for (const status of [403, 429, 500, 503]) {
      API.defaults.adapter = async (config) => {
        throw makeResponseError(status, config.url);
      };
      await expect(API.get("/resource")).rejects.toThrow(`HTTP ${status}`);
    }

    expect(events).toEqual([
      { type: "forbidden", message: "You don't have permission to access this resource." },
      { type: "rate_limit", message: "You are making too many requests. Please slow down." },
      { type: "server_error", message: "Our servers are experiencing issues. Please try again later." },
      { type: "server_error", message: "Our servers are experiencing issues. Please try again later." },
    ]);
    expect(errorSpy).toHaveBeenCalledTimes(4);

    window.removeEventListener("api:error", listener);
  });

  it("dispatches api:error with network_error when error.request exists without error.response", async () => {
    const events = [];
    const listener = (e) => events.push(e.detail);
    window.addEventListener("api:error", listener);

    API.defaults.adapter = async (config) => {
      const err = new Error("Network Error");
      err.config = { url: config.url };
      err.request = {};
      throw err;
    };

    await expect(API.get("/profile")).rejects.toThrow("Network Error");

    expect(events).toEqual([
      {
        type: "network_error",
        message: "Unable to connect to the server. Please check your internet connection.",
      },
    ]);
    window.removeEventListener("api:error", listener);
  });
});
