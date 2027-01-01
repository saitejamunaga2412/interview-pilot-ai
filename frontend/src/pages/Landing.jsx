import React, { useEffect, Suspense, lazy } from "react";
import LandingNavbar from "../components/landing/LandingNavbar";
import LandingHero from "../components/landing/LandingHero";
import LandingPillars from "../components/landing/LandingPillars";
import LandingJourney from "../components/landing/LandingJourney";
import LandingAIPipeline from "../components/landing/LandingAIPipeline";
import LandingCareerVisual from "../components/landing/LandingCareerVisual";
import LandingInteractiveStudio from "../components/landing/LandingInteractiveStudio";
import LandingCTA from "../components/landing/LandingCTA";
import LandingFooter from "../components/landing/LandingFooter";

const LearningUniverse3D = lazy(() => import("../components/landing/LearningUniverse3D"));

export default function Landing() {
  useEffect(() => {
    document.title = "InterviewPilot AI — Placement Operating System";
    window.scrollTo(0, 0);
  }, []);

  return (
    <div className="min-h-screen bg-bg-base text-text-primary font-sans antialiased selection:bg-primary-500/25 selection:text-text-primary overflow-x-hidden">
      {/* 1. Navigation */}
      <LandingNavbar />

      {/* A. Hero — What InterviewPilot AI Does */}
      <LandingHero />

      {/* B. Interactive 3D Domain Architecture & Ecosystem Overview */}
      <Suspense fallback={null}>
        <LearningUniverse3D />
      </Suspense>

      {/* C. Core Platform Capabilities (Five Engines) */}
      <LandingPillars />

      {/* D. Interactive Practice Studio (Aptitude, Coding, Mock, Career Radar) */}
      <LandingInteractiveStudio />

      {/* E. AI Preparation — Mock Interview Feedback & Resume / Analytics */}
      <LandingAIPipeline />
      <LandingCareerVisual />

      {/* F. Placement Journey — Step-by-Step Preparation Process */}
      <LandingJourney />

      {/* G. Final CTA */}
      <LandingCTA />

      {/* Footer */}
      <LandingFooter />
    </div>
  );
}
