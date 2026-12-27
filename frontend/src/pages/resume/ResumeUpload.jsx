import React from 'react';
import { Container } from '../../components/layout';
import { Button } from '../../components/ui/Button';
import { UploadCard } from '../../components/resume/UploadCard';
import { ChevronLeft, ShieldCheck, Sparkles } from 'lucide-react';

export default function ResumeUpload({ dataHook }) {
  const { uploadResume, uploading, uploadedAt, navigateTo } = dataHook;

  return (
    <Container className="py-8 max-w-3xl space-y-6">

      {/* Top Header */}
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => navigateTo("dashboard")}
          leftIcon={<ChevronLeft className="w-4 h-4" />}
          className="cursor-pointer"
        >
          Dashboard
        </Button>
        <div className="h-4 w-px bg-border" />
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-text-primary tracking-tight font-display">
            Upload Resume
          </h1>
          <p className="text-text-secondary text-xs mt-0.5">
            Upload your professional resume in PDF or DOCX format (max 5MB) for layout-aware extraction and ATS scanning.
          </p>
        </div>
      </div>

      {/* Upload Component */}
      <UploadCard
        onUpload={uploadResume}
        uploading={uploading}
        currentFileAt={uploadedAt}
      />

      {/* Security and Privacy Notice */}
      <div className="p-4 rounded-xl border border-border bg-surface-2/40 text-xs text-text-secondary flex items-start gap-3">
        <ShieldCheck className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
        <div className="space-y-0.5">
          <p className="font-semibold text-text-primary">Private & Isolated Storage</p>
          <p className="text-[11px] leading-relaxed">
            Your documents are validated against MIME forgery, stored with cryptographically random identifiers, and accessible only to your authenticated account.
          </p>
        </div>
      </div>

    </Container>
  );
}
