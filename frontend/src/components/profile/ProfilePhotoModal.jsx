import React, { useState, useEffect, useRef } from "react";
import { Camera, Upload, X, Check, AlertCircle, Image as ImageIcon } from "lucide-react";
import { uploadProfilePhoto } from "../../services/profileApi";
import { useAuth } from "../../hooks/useAuth";

const ALLOWED_MIME_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024; // 2MB

export default function ProfilePhotoModal({
  isOpen,
  onClose,
  currentPhoto = null,
  userName = "User",
  onSuccess
}) {
  const { refreshProfile } = useAuth() || {};
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const fileInputRef = useRef(null);

  // Clean up object URLs to prevent memory leaks
  useEffect(() => {
    return () => {
      if (previewUrl && previewUrl.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  // Reset state when modal opens or closes
  useEffect(() => {
    if (isOpen) {
      setSelectedFile(null);
      setPreviewUrl(null);
      setErrorMsg("");
      setSuccessMsg("");
    }
  }, [isOpen]);

  // Handle escape key to close
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape" && !uploading && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, uploading, onClose]);

  if (!isOpen) return null;

  const handleFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setErrorMsg("");
    setSuccessMsg("");

    // Validate MIME type
    if (!ALLOWED_MIME_TYPES.includes(file.type)) {
      setErrorMsg("Unsupported file type. Only JPEG, PNG, and WebP images are allowed.");
      setSelectedFile(null);
      setPreviewUrl(null);
      return;
    }

    // Validate file size (max 2MB)
    if (file.size > MAX_FILE_SIZE_BYTES) {
      const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
      setErrorMsg(`File size (${sizeMb} MB) exceeds the 2MB limit. Please choose a smaller image.`);
      setSelectedFile(null);
      setPreviewUrl(null);
      return;
    }

    // Generate local preview URL
    if (previewUrl && previewUrl.startsWith("blob:")) {
      URL.revokeObjectURL(previewUrl);
    }
    const blobUrl = URL.createObjectURL(file);
    setSelectedFile(file);
    setPreviewUrl(blobUrl);
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      setErrorMsg("Please select an image file first.");
      return;
    }

    try {
      setUploading(true);
      setErrorMsg("");
      setSuccessMsg("");

      const response = await uploadProfilePhoto(selectedFile);
      if (response?.success) {
        setSuccessMsg("Profile photo uploaded successfully!");
        
        // Refresh auth context so all components see the updated avatar
        if (refreshProfile) {
          try {
            await refreshProfile();
          } catch {
            // Ignore background refresh errors
          }
        }

        if (onSuccess) {
          onSuccess(response.data?.user || response.data, response.data?.completion);
        }

        setTimeout(() => {
          onClose();
        }, 1200);
      } else {
        setErrorMsg(response?.message || "Failed to upload profile photo.");
      }
    } catch (err) {
      const msg = err.response?.data?.message || err.response?.data?.detail?.message || err.message || "Failed to upload photo.";
      setErrorMsg(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setUploading(false);
    }
  };

  const userInitials = (userName || "U").trim().slice(0, 2).toUpperCase();

  return (
    <div 
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in"
      role="dialog"
      aria-modal="true"
      aria-labelledby="photo-modal-title"
    >
      <div 
        className="bg-surface border border-border rounded-2xl w-full max-w-md p-6 shadow-2xl relative overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-border pb-4 mb-5">
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-lg bg-primary-500/10 text-primary-400">
              <Camera className="w-5 h-5" />
            </div>
            <div>
              <h2 id="photo-modal-title" className="text-base font-extrabold text-text-primary font-display">
                Profile Photo
              </h2>
              <p className="text-xs text-text-muted">
                JPG, PNG, or WebP • Max 2MB
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={uploading}
            className="p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-surface-2 transition disabled:opacity-50 cursor-pointer"
            aria-label="Close dialog"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Preview Area */}
        <div className="flex flex-col items-center justify-center py-4">
          <div className="relative group w-32 h-32 rounded-full overflow-hidden border-4 border-border bg-surface-2 flex items-center justify-center shadow-inner">
            {previewUrl ? (
              <img
                src={previewUrl}
                alt="Selected preview"
                className="w-full h-full object-cover"
              />
            ) : currentPhoto ? (
              <img
                src={currentPhoto}
                alt={userName}
                className="w-full h-full object-cover"
                onError={(e) => {
                  e.currentTarget.style.display = "none";
                }}
              />
            ) : (
              <span className="text-3xl font-bold font-mono text-text-muted">
                {userInitials}
              </span>
            )}

            {uploading && (
              <div className="absolute inset-0 bg-black/60 flex flex-col items-center justify-center gap-2">
                <div className="w-8 h-8 border-3 border-primary-400 border-t-transparent rounded-full animate-spin" />
                <span className="text-[11px] text-white font-mono font-medium">Uploading...</span>
              </div>
            )}
          </div>

          {selectedFile ? (
            <div className="mt-3 text-center">
              <span className="text-xs font-semibold text-text-primary block truncate max-w-xs font-mono">
                {selectedFile.name}
              </span>
              <span className="text-[11px] text-text-muted font-mono">
                {(selectedFile.size / 1024).toFixed(1)} KB
              </span>
            </div>
          ) : (
            <p className="text-xs text-text-secondary mt-3 text-center">
              {currentPhoto ? "Select a new image to replace current photo" : "Select an image to preview before uploading"}
            </p>
          )}
        </div>

        {/* Hidden File Input */}
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={handleFileSelect}
          className="hidden"
          disabled={uploading}
          data-testid="profile-photo-file-input"
        />

        {/* Error message */}
        {errorMsg && (
          <div className="mb-4 p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-xs flex items-center gap-2" role="alert">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Success message */}
        {successMsg && (
          <div className="mb-4 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs flex items-center gap-2" role="status">
            <Check className="w-4 h-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Action Buttons */}
        <div className="flex gap-3 pt-3 border-t border-border mt-2">
          {!selectedFile ? (
            <>
              <button
                type="button"
                onClick={onClose}
                disabled={uploading}
                className="flex-1 py-2.5 rounded-xl border border-border text-text-secondary hover:bg-surface-2 text-xs font-bold font-mono transition cursor-pointer"
              >
                CANCEL
              </button>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={uploading}
                className="flex-1 py-2.5 rounded-xl bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold font-mono transition shadow-md flex items-center justify-center gap-2 cursor-pointer"
              >
                <Upload className="w-4 h-4" />
                <span>CHOOSE PHOTO</span>
              </button>
            </>
          ) : (
            <>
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
                disabled={uploading}
                className="py-2.5 px-4 rounded-xl border border-border text-text-secondary hover:bg-surface-2 text-xs font-bold font-mono transition cursor-pointer"
              >
                RESET
              </button>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={uploading}
                className="py-2.5 px-4 rounded-xl border border-border text-text-primary hover:bg-surface-2 text-xs font-bold font-mono transition cursor-pointer"
              >
                CHANGE
              </button>
              <button
                type="button"
                onClick={handleUpload}
                disabled={uploading}
                className="flex-1 py-2.5 rounded-xl bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold font-mono transition shadow-md flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              >
                {uploading ? (
                  <>
                    <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    <span>UPLOADING...</span>
                  </>
                ) : (
                  <>
                    <Check className="w-4 h-4" />
                    <span>CONFIRM & UPLOAD</span>
                  </>
                )}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

