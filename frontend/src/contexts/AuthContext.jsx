import { createContext, useContext, useEffect, useMemo, useState } from "react";
import API from "../services/api";
import { clearDashboardCache } from "../hooks/useDashboardData";

// Draft keys are not account-namespaced; clearing all matching keys on logout
// is an intentional shared-browser privacy tradeoff to prevent cross-user leakage
// while preserving unrelated preferences such as theme.
function clearUserDraftStorage() {
  Object.keys(localStorage)
    .filter(
      (k) =>
        k.startsWith("coding:draft:") ||
        k.startsWith("interview:draft:") ||
        k.startsWith("interview:completed:")
    )
    .forEach((k) => localStorage.removeItem(k));
}

export const AuthContext = createContext(null);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
};

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("token"));
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    const handleUnauthorized = () => {
      localStorage.removeItem("token");
      clearUserDraftStorage();
      clearDashboardCache();
      setToken(null);
      setUser(null);
      setAuthLoading(false);
    };

    window.addEventListener("auth:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("auth:unauthorized", handleUnauthorized);
  }, []);

  useEffect(() => {
    const bootstrapAuth = async () => {
      if (!token) {
        setUser(null);
        setAuthLoading(false);
        return;
      }

      try {
        const response = await API.get("/profile");
        const userData = response.data?.data?.user || response.data?.data || null;
        if (!userData || (!userData.id && !userData._id)) {
          throw new Error("Invalid user profile payload");
        }
        setUser(userData);
      } catch (error) {
        console.warn("Profile fetch failed:", error.message);
        const status = error.response?.status;
        if (status === 401 || status === 403 || status === 404) {
          localStorage.removeItem("token");
          setToken(null);
          setUser(null);
        } else if (!error.response) {
          // Transient network error or offline - retain token, but do not set user
          console.warn("Network error during auth bootstrap. Retaining token.");
          setUser(null);
        } else {
          // Server error 500+
          setUser(null);
        }
      } finally {
        setAuthLoading(false);
      }
    };

    bootstrapAuth();
  }, [token]);

  const login = ({ token: authToken, user: authUser }) => {
    localStorage.setItem("token", authToken);
    setToken(authToken);
    setUser(authUser || null);
    setAuthLoading(false);
  };

  const logout = async () => {
    try {
      if (localStorage.getItem("token")) {
        await API.post("/auth/logout");
      }
    } catch {
      // Best-effort server revocation; always clear local session state below.
    } finally {
      localStorage.removeItem("token");
      clearUserDraftStorage();
      clearDashboardCache();
      setToken(null);
      setUser(null);
      setAuthLoading(false);
    }
  };

  const refreshProfile = async () => {
    if (!token) return null;
    try {
      const response = await API.get("/profile");
      const userData = response.data?.data?.user || response.data?.data || null;
      setUser(userData);
      return userData;
    } catch (err) {
      if (err.response?.status === 401 || err.response?.status === 403 || err.response?.status === 404) {
        localStorage.removeItem("token");
        setToken(null);
        setUser(null);
      }
      return null;
    }
  };

  const value = useMemo(
    () => ({
      user,
      token,
      authLoading,
      isAuthenticated: Boolean(token && user),
      login,
      logout,
      refreshProfile,
      setUser
    }),
    [user, authLoading, token]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}