import React, { useEffect } from 'react';
import { useResumeData } from '../../hooks/useResumeData';
import { ToastProvider, useToast } from '../../components/ui/Toast';
import { Container } from '../../components/layout';
import { FileText, FileSearch, Code2, History, FileUp, Sparkles } from 'lucide-react';

import ResumeDashboard from './ResumeDashboard';
import ResumeUpload from './ResumeUpload';
import ResumeAnalysis from './ResumeAnalysis';
import ATSAnalysis from './ATSAnalysis';
import ResumeHistory from './ResumeHistory';
import ResumeImprove from './ResumeImprove';

function ResumeContent() {
  const dataHook = useResumeData();
  const { addToast } = useToast();
  const { activeView, navigateTo, atsHistory } = dataHook;

  useEffect(() => {
    if (dataHook.toast?.message) {
      addToast({
        title: dataHook.toast.message,
        variant: dataHook.toast.type || 'info'
      });
    }
  }, [dataHook.toast, addToast]);

  const navItems = [
    { id: 'dashboard', label: 'Overview', icon: FileText },
    { id: 'ats', label: 'ATS Scanner', icon: FileSearch },
    { id: 'analysis', label: 'Extracted Skills & Content', icon: Code2 },
    { id: 'improve', label: 'AI Improve & Update', icon: Sparkles },
    { id: 'history', label: `Analysis History (${atsHistory?.length || 0})`, icon: History },
    { id: 'upload', label: 'Upload File', icon: FileUp },
  ];

  const renderView = () => {
    switch (activeView) {
      case 'dashboard':
        return <ResumeDashboard dataHook={dataHook} />;
      case 'upload':
        return <ResumeUpload dataHook={dataHook} />;
      case 'analysis':
        return <ResumeAnalysis dataHook={dataHook} />;
      case 'improve':
        return <ResumeImprove dataHook={dataHook} />;
      case 'ats':
        return <ATSAnalysis dataHook={dataHook} />;
      case 'history':
        return <ResumeHistory dataHook={dataHook} />;
      default:
        return <ResumeDashboard dataHook={dataHook} />;
    }
  };

  return (
    <div className="min-h-screen bg-bg-base transition-colors duration-200 flex flex-col">
      {/* Top persistent subnav bar */}
      <div className="border-b border-border bg-surface/90 backdrop-blur sticky top-0 z-20">
        <Container className="py-2">
          <div className="flex items-center gap-1.5 overflow-x-auto text-xs font-medium">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeView === item.id || (!activeView && item.id === 'dashboard');
              return (
                <button
                  key={item.id}
                  onClick={() => navigateTo(item.id)}
                  className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 shrink-0 transition-colors cursor-pointer ${
                    isActive
                      ? "bg-primary-500/10 text-primary-600 dark:text-primary-400 font-bold border border-primary-500/30"
                      : "text-text-secondary hover:text-text-primary hover:bg-surface-2"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        </Container>
      </div>

      <main className="flex-1 flex flex-col">
        {renderView()}
      </main>
    </div>
  );
}

export default function Resume() {
  return (
    <ToastProvider>
      <ResumeContent />
    </ToastProvider>
  );
}
