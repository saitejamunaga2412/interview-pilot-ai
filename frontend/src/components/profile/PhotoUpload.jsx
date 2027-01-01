import React, { useState, useEffect, useRef } from "react";
import { uploadProfilePhoto } from "../../services/profileApi";
import { FiCamera, FiUploadCloud, FiCheck, FiX, FiAlertCircle } from "react-icons/fi";
import { useAuth } from "../../hooks/useAuth";

const ALLOWED_MIME_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024; // 2MB

function PhotoUpload({ currentPhoto, onUploadSuccess, onUploadError }) {
  const { refreshProfile } = useAuth() || {};
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const fileInputRef = useRef(null);

  useEffect(() => {
    return () => {
      if (previewUrl && previewUrl.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setErrorMsg("");
    setSuccessMsg("");

    // Client-side MIME validation
    if (!ALLOWED_MIME_TYPES.includes(file.type)) {
      setErrorMsg("Invalid file type. Only JPG, PNG, and WEBP images are supported.");
      setSelectedFile(null);
      setPreviewUrl(null);
      return;
    }

    // Client-side size validation
    if (file.size > MAX_FILE_SIZE_BYTES) {
      const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
      setErrorMsg(`File is too large (${sizeMb} MB). Maximum photo size is 2 MB.`);
      setSelectedFile(null);
      setPreviewUrl(null);
      return;
    }

    if (previewUrl && previewUrl.startsWith("blob:")) {
      URL.revokeObjectURL(previewUrl);
    }
    const blobUrl = URL.createObjectURL(file);
    setSelectedFile(file);
    setPreviewUrl(blobUrl);
  };

  const handleConfirmUpload = async () => {
    if (!selectedFile) return;

    try {
      setUploading(true);
      setErrorMsg("");
      setSuccessMsg("");

      const data = await uploadProfilePhoto(selectedFile);
      if (data.success) {
        setSuccessMsg("Photo uploaded successfully!");
        setSelectedFile(null);
        if (refreshProfile) {
          try {
            await refreshProfile();
          } catch {
            // Non-blocking
          }
        }
        if (onUploadSuccess) {
          onUploadSuccess(data.data.user, data.data.completion);
        }
      } else {
        setErrorMsg(data.message || "Failed to upload photo");
        if (onUploadError) onUploadError(data.message);
      }
    } catch (err) {
      const msg = err.response?.data?.message || err.response?.data?.detail?.message || "Failed to upload photo";
      setErrorMsg(typeof msg === "string" ? msg : JSON.stringify(msg));
      if (onUploadError) onUploadError(msg);
    } finally {
      setUploading(false);
    }
  };

  const displayPhotoUrl = previewUrl || currentPhoto;

  return (
    <div className="bg-surface border border-border rounded-2xl p-6 shadow-sm">
      <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider mb-4 font-mono">
        Profile Photo
      </h3>
      <div className="flex flex-col sm:flex-row items-center gap-6">
        {/* Photo Preview Container */}
        <div className="relative group shrink-0">
          <div className="w-24 h-24 rounded-full border-2 border-border overflow-hidden bg-surface-2 flex items-center justify-center shadow-inner relative">
            {displayPhotoUrl ? (
              <img
                src={displayPhotoUrl}
                alt="Profile Preview"
                className="w-full h-full object-cover"
                onError={(e) => {
                  e.currentTarget.style.display = "none";
                }}
              />
            ) : (
              <span className="text-3xl text-text-muted">👤</span>
            )}
            {uploading && (
              <div className="absolute inset-0 bg-black/50 flex items-center justify-center">
                <div className="w-6 h-6 border-2 border-primary-400 border-t-transparent rounded-full animate-spin" />
              </div>
            )}
          </div>

          <label
            className="absolute bottom-0 right-0 bg-primary-600 hover:bg-primary-500 text-white rounded-full p-2 cursor-pointer shadow-md transition hover:scale-105"
            title="Choose new photo"
          >
            <FiCamera className="w-4 h-4" />
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handleFileChange}
              className="hidden"
              disabled={uploading}
              data-testid="photo-upload-input"
            />
          </label>
        </div>

        {/* Upload Description / Status */}
        <div className="flex-1 text-center sm:text-left">
          <p className="text-xs text-text-secondary leading-relaxed mb-3">
            Supported formats: JPG, PNG, WEBP. Max size: 2 MB.
            Uploading a new photo replaces the previous one automatically.
          </p>

          {/* If file is selected and waiting confirmation */}
          {selectedFile && !uploading && (
            <div className="flex flex-wrap items-center gap-2 mb-3">
              <span className="text-xs font-mono text-text-primary font-semibold">
                Ready: {selectedFile.name} ({(selectedFile.size / 1024).toFixed(1)} KB)
              </span>
              <button
                type="button"
                onClick={handleConfirmUpload}
                className="px-3 py-1.5 rounded-lg bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold font-mono transition flex items-center gap-1.5 cursor-pointer shadow-sm"
              >
                <FiUploadCloud className="w-3.5 h-3.5" />
                <span>Upload</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setSelectedFile(null);
                  if (previewUrl && previewUrl.startsWith("blob:")) {
                    URL.revokeObjectURL(previewUrl);
                  }
                  setPreviewUrl(null);
                  if (fileInputRef.current) fileInputRef.current.value = "";
                }}
                className="px-2.5 py-1.5 rounded-lg border border-border text-text-muted hover:text-text-primary text-xs font-mono transition cursor-pointer"
              >
                <FiX className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Validation and status messages */}
          {errorMsg && (
            <div className="text-xs text-red-400 font-medium bg-red-500/10 border border-red-500/20 rounded-xl px-3 py-2 mt-2 flex items-center gap-1.5">
              <FiAlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}
          {successMsg && (
            <div className="text-xs text-emerald-400 font-medium bg-emerald-500/10 border border-emerald-500/20 rounded-xl px-3 py-2 mt-2 flex items-center justify-center sm:justify-start gap-1.5">
              <FiCheck className="w-4 h-4 shrink-0 text-emerald-400" />
              <span>{successMsg}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default PhotoUpload;
