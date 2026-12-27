import React, { useRef, useState } from 'react';
import { Card, CardContent } from '../ui/Card';
import { Button } from '../ui/Button';
import { FileUp, FileText, CheckCircle2, X, ShieldAlert, Sparkles } from 'lucide-react';
import { cn } from '../../utils/cn';

export const UploadCard = ({ onUpload, uploading, currentFileAt }) => {
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileError, setFileError] = useState(null);
  const inputRef = useRef(null);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      handleFile(e.target.files[0]);
    }
  };

  const handleFile = (file) => {
    setFileError(null);
    const ext = file.name.split('.').pop().toLowerCase();
    if (!['pdf', 'docx'].includes(ext)) {
      setFileError("Only PDF and DOCX resume formats are supported.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setFileError("File size exceeds the 5MB limit.");
      return;
    }
    setSelectedFile(file);
  };

  const clearFile = () => {
    setSelectedFile(null);
    setFileError(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  const triggerUpload = () => {
    if (selectedFile) {
      onUpload(selectedFile);
    }
  };

  return (
    <Card className="border-border bg-surface shadow-sm">
      <CardContent className="p-6 sm:p-8 space-y-4">

        {fileError && (
          <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            <span>{fileError}</span>
          </div>
        )}

        <div
          className={cn(
            "border-2 border-dashed rounded-2xl p-8 sm:p-10 flex flex-col items-center justify-center transition-all text-center relative cursor-pointer",
            dragActive ? "border-primary-500 bg-primary-500/10" : "border-border bg-surface-2/40 hover:border-primary-500/50",
            selectedFile ? "border-emerald-500/60 bg-emerald-500/5" : ""
          )}
          onDragEnter={handleDrag}
          onDragLeave={handleDrag}
          onDragOver={handleDrag}
          onDrop={handleDrop}
          onClick={() => !selectedFile && inputRef.current?.click()}
        >
          {/* Hidden Accessibility Input */}
          <input
            ref={inputRef}
            type="file"
            className="hidden"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            onChange={handleChange}
            disabled={uploading}
            aria-label="Upload Resume File"
          />

          {!selectedFile ? (
            <>
              <div className="w-14 h-14 bg-primary-500/10 text-primary-500 dark:text-primary-400 rounded-2xl flex items-center justify-center mb-4">
                <FileUp className="w-7 h-7" />
              </div>
              <h3 className="text-lg font-bold text-text-primary mb-1 font-display">
                Upload your Resume
              </h3>
              <p className="text-text-secondary text-xs mb-5 max-w-sm leading-relaxed">
                Drag and drop your PDF or DOCX file here, or click to browse from your computer.
              </p>
              <Button
                onClick={(e) => {
                  e.stopPropagation();
                  inputRef.current?.click();
                }}
                disabled={uploading}
                size="sm"
                className="text-xs"
              >
                Browse Files
              </Button>
              <div className="flex items-center gap-3 text-[11px] text-text-muted mt-5 font-mono">
                <span>PDF &amp; DOCX</span>
                <span>&bull;</span>
                <span>MAX 5MB</span>
                <span>&bull;</span>
                <span>PRIVATE STORAGE</span>
              </div>
            </>
          ) : (
            <>
              <div className="w-14 h-14 bg-emerald-500/10 text-emerald-500 dark:text-emerald-400 rounded-2xl flex items-center justify-center mb-3 relative">
                <FileText className="w-7 h-7" />
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    clearFile();
                  }}
                  disabled={uploading}
                  className="absolute -top-2 -right-2 bg-rose-500 hover:bg-rose-600 text-white rounded-full p-1 transition disabled:opacity-50 cursor-pointer shadow-md"
                  aria-label="Remove selected file"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
              <h3 className="text-base font-bold text-text-primary mb-1 truncate max-w-xs">{selectedFile.name}</h3>
              <p className="text-text-secondary text-xs mb-5">
                {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • Ready to upload & parse
              </p>
              <Button
                variant="primary"
                onClick={(e) => {
                  e.stopPropagation();
                  triggerUpload();
                }}
                isLoading={uploading}
                leftIcon={<CheckCircle2 className="w-4 h-4" />}
                className="text-xs font-bold"
              >
                {currentFileAt ? "Replace Resume & Scan" : "Upload & Analyze"}
              </Button>
            </>
          )}
        </div>

        {currentFileAt && !selectedFile && (
           <div className="p-3.5 rounded-xl border border-border bg-surface-2/40 text-center text-xs text-text-secondary flex flex-col items-center gap-1">
             <p className="text-text-primary font-medium">You have an active resume on file.</p>
             <p className="text-[11px] text-text-muted">Last uploaded: {currentFileAt.toLocaleDateString()}</p>
           </div>
        )}
      </CardContent>
    </Card>
  );
};
