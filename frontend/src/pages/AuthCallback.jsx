import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { motion } from "framer-motion";
import { AlertCircle, CheckCircle2, ArrowRight } from "lucide-react";
import API from "../services/api";
import { useAuth } from "../hooks/useAuth";

export default function AuthCallback() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { login } = useAuth();
  const [statusText, setStatusText] = useState("Completing Google authentication...");
  const [error, setError] = useState(null);

  useEffect(() => {
    const errorParam = searchParams.get("error");
    const codeParam = searchParams.get("code") || searchParams.get("ticket");

    // Immediately remove sensitive credentials or error params from the browser address bar
    if (codeParam || errorParam) {
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (errorParam) {
      if (errorParam === "account_exists_with_password") {
        setError("An account with this email address was registered using password authentication. Please sign in with your email and password.");
      } else if (errorParam === "oauth_cancelled") {
        setError("Google authentication was cancelled.");
      } else if (errorParam === "service_unavailable") {
        setError("Google authentication service is currently unavailable. Please try again later.");
      } else {
        setError(`Google authentication notice: ${errorParam}`);
      }
      return;
    }

    if (!codeParam) {
      setError("No authorization exchange code found in URL.");
      return;
    }

    let isMounted = true;

    const exchangeCode = async () => {
      try {
        setStatusText("Exchanging credentials securely...");
        const res = await API.post(
          "/auth/google/exchange",
          { code: codeParam },
          {
            headers: {
              "X-OAuth-Exchange": "1"
            }
          }
        );
        if (isMounted) {
          login(res.data.data);
          setStatusText("Authentication verified! Redirecting to dashboard...");
          setTimeout(() => {
            navigate("/dashboard");
          }, 400);
        }
      } catch (err) {
        if (isMounted) {
          let msg = "Failed to complete Google authentication. The session may have expired.";
          if (err.response?.data?.detail?.message) {
            msg = err.response.data.detail.message;
          } else if (err.response?.data?.message) {
            msg = err.response.data.message;
          }
          setError(msg);
        }
      }
    };

    exchangeCode();

    return () => {
      isMounted = false;
    };
  }, [searchParams, login, navigate]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-bg-base text-text-primary px-4">
      <div className="w-full max-w-md p-8 rounded-2xl bg-surface border border-border shadow-xl text-center space-y-6">
        
        {/* Brand Header */}
        <div className="flex items-center justify-center gap-2.5">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-primary-500 to-secondary-500 flex items-center justify-center text-white font-bold text-sm shadow-md shadow-primary-500/20">
            IP
          </div>
          <span className="font-bold text-lg tracking-tight text-text-primary font-display">
            InterviewPilot AI
          </span>
        </div>

        {error ? (
          <div className="space-y-4">
            <div className="w-12 h-12 mx-auto rounded-full bg-error-500/10 border border-error-500/30 flex items-center justify-center text-error-400">
              <AlertCircle className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-text-primary">Authentication Issue</h2>
              <p className="text-text-secondary text-sm mt-2 leading-relaxed">
                {error}
              </p>
            </div>
            <div className="pt-2">
              <Link
                to="/login"
                className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-semibold text-sm text-white bg-gradient-to-r from-primary-600 to-secondary-500 hover:from-primary-500 hover:to-secondary-400 shadow-md shadow-primary-600/20 transition-all"
              >
                <span>Back to Login</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="w-12 h-12 mx-auto rounded-full border-2 border-primary-500/30 border-t-primary-500 animate-spin" />
            <div>
              <h2 className="text-lg font-bold text-text-primary">Signing in with Google</h2>
              <p className="text-text-muted text-sm mt-1">{statusText}</p>
            </div>
          </div>
        )}

      </div>
    </div>
  );
}

