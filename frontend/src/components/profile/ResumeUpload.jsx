import React, { useState } from "react";
import { uploadResume } from "../../services/profileApi";
import { downloadAuthenticatedMedia } from "../../utils/useAuthenticatedMedia";
import { FiFileText, FiUploadCloud, FiCheck, FiDownload, FiAlertCircle } from "react-icons/fi";
import { useAuth } from "../../hooks/useAuth";

function ResumeUpload({ currentResumeUrl, onUploadSuccess, onUploadError }) {
  const { refreshProfile } = useAuth() || {};
  const [uploading, setUploading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const resumeFileName = currentResumeUrl
    ? currentResumeUrl.substring(currentResumeUrl.lastIndexOf("/") + 1)
    : "";

  const handleDownloadResume = async () => {
    if (!currentResumeUrl || downloading) return;
    setErrorMsg("");
    try {
      setDownloading(true);
      await downloadAuthenticatedMedia(currentResumeUrl, resumeFileName || "resume.pdf");
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail?.message || err?.message || "Failed to download resume.");
    } finally {
      setDownloading(false);
    }
  };

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setErrorMsg("");
    setSuccessMsg("");

    // Client-side validations
    if (file.type !== "application/pdf") {
      setErrorMsg("Invalid file type. Only PDF documents are supported.");
      return;
    }

    const maxSize = 5 * 1024 * 1024; // 5MB
    if (file.size > maxSize) {
      const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
      setErrorMsg(`File is too large (${sizeMb} MB). Maximum resume size is 5 MB.`);
      return;
    }

    try {
      setUploading(true);
      const data = await uploadResume(file);
      if (data.success) {
        setSuccessMsg("Resume uploaded successfully!");
        if (refreshProfile) {
          try {
            await refreshProfile();
          } catch {
            // Non-blocking
          }
        }
        if (onUploadSuccess) {
          onUploadSuccess(data.data?.user || data.data, data.data?.completion);
        }
      } else {
        setErrorMsg(data.message || "Failed to upload resume");
      }
    } catch (err) {
      const msg = err.response?.data?.message || err.response?.data?.detail?.message || "Failed to upload resume";
      setErrorMsg(typeof msg === "string" ? msg : JSON.stringify(msg));
      if (onUploadError) onUploadError(msg);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="bg-surface border border-border rounded-2xl p-6 shadow-sm">
      <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider mb-4 font-mono flex items-center justify-between">
        <span>RESUME & DOCUMENTS</span>
        <span className="text-[10px] text-text-muted font-normal lowercase font-mono">PDF • max 5MB</span>
      </h3>

      <div className="flex flex-col md:flex-row items-stretch md:items-center gap-6">
        {/* Upload visual card */}
        <label className="flex-1 flex flex-col items-center justify-center border-2 border-dashed border-border hover:border-primary-400 rounded-xl p-6 cursor-pointer bg-bg-base/40 hover:bg-surface-2 transition group">
          <input
            type="file"
            accept="application/pdf"
            onChange={handleFileChange}
            className="hidden"
            disabled={uploading}
            data-testid="resume-file-input"
          />
          {uploading ? (
            <div className="flex flex-col items-center">
              <div className="w-8 h-8 border-3 border-primary-500 border-t-transparent rounded-full animate-spin mb-2" />
              <span className="text-xs text-text-muted font-mono font-medium">Uploading document...</span>
            </div>
          ) : (
            <div className="text-center">
              <FiUploadCloud className="w-8 h-8 text-text-muted group-hover:text-primary-400 mx-auto mb-2 transition" />
              <span className="text-xs text-primary-400 font-semibold block font-mono">
                Click to upload new PDF
              </span>
              <span className="text-[10px] text-text-muted mt-0.5 block font-mono">
                Allowed format: PDF. Max size: 5 MB
              </span>
            </div>
          )}
        </label>

        {/* Current file status card */}
        {currentResumeUrl ? (
          <div className="flex-1 border border-border bg-bg-base/60 rounded-xl p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <FiFileText className="w-5 h-5 text-primary-400 shrink-0" />
                <span className="text-xs font-bold text-text-primary font-mono truncate" title={resumeFileName}>
                  {resumeFileName || "resume.pdf"}
                </span>
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed font-mono">
                Resume verified and stored. Re-uploading replaces the active file.
              </p>
            </div>

            <div className="mt-4">
              <button
                type="button"
                onClick={handleDownloadResume}
                disabled={downloading}
                data-testid="resume-download-link"
                className="inline-flex items-center gap-1.5 bg-primary-500/15 hover:bg-primary-500/25 disabled:opacity-60 text-primary-300 hover:text-white border border-primary-500/30 text-xs font-semibold px-4 py-2 rounded-xl transition font-mono cursor-pointer"
              >
                <FiDownload className="w-3.5 h-3.5" />
                <span>{downloading ? "Downloading..." : "View / Download Resume"}</span>
              </button>
            </div>
          </div>
        ) : (
          <div className="flex-1 border border-dashed border-border bg-bg-base/30 rounded-xl p-4 flex items-center justify-center text-center">
            <p className="text-xs text-text-muted italic font-mono">No resume uploaded yet.</p>
          </div>
        )}
      </div>

      {/* Validation and Status notifications */}
      {errorMsg && (
        <div className="text-xs text-red-400 font-medium bg-red-500/10 border border-red-500/20 rounded-xl px-3 py-2 mt-4 flex items-center gap-1.5" role="alert">
          <FiAlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}
      {successMsg && (
        <div className="text-xs text-emerald-400 font-medium bg-emerald-500/10 border border-emerald-500/20 rounded-xl px-3 py-2 mt-4 flex items-center gap-1.5" role="status">
          <FiCheck className="w-4 h-4 shrink-0 text-emerald-400" />
          <span>{successMsg}</span>
        </div>
      )}
    </div>
  );
}

export default ResumeUpload;
