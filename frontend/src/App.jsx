import React, { Suspense, lazy } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import ProtectedRoute from "./layouts/ProtectedRoute";
import { ToastProvider } from "./components/ui/Toast";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { LoadingState, EmptyState } from "./components/ui/States";
import { Button } from "./components/ui/Button";
import GlobalLayout from "./layouts/GlobalLayout";

import { useAuth } from "./hooks/useAuth";

// Lazy-loaded routes
const Home = lazy(() => import("./pages/Home"));
const Landing = lazy(() => import("./pages/Landing"));
const Login = lazy(() => import("./pages/Login"));
const Register = lazy(() => import("./pages/Register"));
const ForgotPassword = lazy(() => import("./pages/ForgotPassword"));
const ResetPassword = lazy(() => import("./pages/ResetPassword"));
const AuthCallback = lazy(() => import("./pages/AuthCallback"));
const Privacy = lazy(() => import("./pages/Privacy"));
const Terms = lazy(() => import("./pages/Terms"));
const Profile = lazy(() => import("./pages/profile/Profile"));
const Settings = lazy(() => import("./pages/profile/Settings"));
const NotificationCenter = lazy(() => import("./pages/notifications/NotificationCenter"));
const Interview = lazy(() => import("./pages/Interview"));
const Result = lazy(() => import("./pages/Result"));
const History = lazy(() => import("./pages/history/History"));
const Resume = lazy(() => import("./pages/resume/Resume"));
const InterviewDetails = lazy(() => import("./pages/InterviewDetails"));
const CareerAssessment = lazy(() => import("./pages/CareerAssessment"));
const ArenaDashboard = lazy(() => import("./pages/ArenaDashboard"));
const Arena = lazy(() => import("./pages/Arena"));
const LearningPlatform = lazy(() => import("./pages/learning/LearningPlatform"));
const TopicDetails = lazy(() => import("./pages/learning/TopicDetails"));
const PatternPage = lazy(() => import("./pages/PatternPage"));
const CompanyList = lazy(() => import("./pages/company/CompanyList"));
const CompanyDetails = lazy(() => import("./pages/company/CompanyDetails"));
const CareerAdvisor = lazy(() => import("./pages/CareerAdvisor"));
const MyJourney = lazy(() => import("./pages/journey/MyJourney"));
const Aptitude = lazy(() => import("./pages/Aptitude"));
const TopicLearningPage = lazy(() => import("./pages/aptitude/TopicLearningPage"));
const PracticeHub = lazy(() => import("./pages/PracticeHub"));
const MistakeBook = lazy(() => import("./pages/mistakes/MistakeBook"));
const PlacementSimulation = lazy(() => import("./pages/simulation/PlacementSimulation"));
const ReviewerPortal = lazy(() => import("./pages/simulation/ReviewerPortal"));
const AdminDashboard = lazy(() => import("./pages/admin/AdminDashboard"));
const ProjectsPage = lazy(() => import("./pages/projects/ProjectsPage"));

// Assessment Platform
const AssessmentDashboard = lazy(() => import("./pages/assessment/AssessmentDashboard"));
const AssessmentHistory = lazy(() => import("./pages/assessment/AssessmentHistory"));
const AssessmentTest = lazy(() => import("./pages/assessment/AssessmentTest"));
const AssessmentResult = lazy(() => import("./pages/assessment/AssessmentResult"));

function App() {
  return (
    <ErrorBoundary>
      <ToastProvider>
        <BrowserRouter>
          <GlobalLayout>
            <Suspense fallback={
              <div className="h-full flex items-center justify-center bg-bg-base">
                <LoadingState text="Loading module..." />
              </div>
            }>
              <Routes>
                <Route path="/" element={<Landing />} />
                <Route path="/landing" element={<Landing />} />
                <Route path="/dashboard" element={<ProtectedRoute><Home /></ProtectedRoute>} />
                <Route path="/login" element={<Login />} />
                <Route path="/register" element={<Register />} />
                <Route path="/auth/callback" element={<AuthCallback />} />
                <Route path="/forgot-password" element={<ForgotPassword />} />
                <Route path="/reset-password" element={<ResetPassword />} />
                <Route path="/privacy" element={<Privacy />} />
                <Route path="/terms" element={<Terms />} />

                <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
                <Route path="/journey" element={<ProtectedRoute><MyJourney /></ProtectedRoute>} />
                <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
                <Route path="/notifications" element={<ProtectedRoute><NotificationCenter /></ProtectedRoute>} />
                <Route path="/interview" element={<ProtectedRoute><Interview /></ProtectedRoute>} />
                <Route path="/result" element={<ProtectedRoute><Result /></ProtectedRoute>} />
                <Route path="/history" element={<ProtectedRoute><History /></ProtectedRoute>} />
                <Route path="/history/:sessionId" element={<ProtectedRoute><InterviewDetails /></ProtectedRoute>} />
                <Route path="/resume" element={<ProtectedRoute><Resume /></ProtectedRoute>} />
                <Route path="/projects" element={<ProtectedRoute><ProjectsPage /></ProtectedRoute>} />
                <Route path="/mistakes" element={<ProtectedRoute><MistakeBook /></ProtectedRoute>} />
                <Route path="/simulation" element={<ProtectedRoute><PlacementSimulation /></ProtectedRoute>} />
                <Route path="/simulation/reviewer" element={<ProtectedRoute><ReviewerPortal /></ProtectedRoute>} />
                <Route path="/admin" element={<ProtectedRoute><AdminDashboard /></ProtectedRoute>} />
                <Route path="/admin/dashboard" element={<ProtectedRoute><AdminDashboard /></ProtectedRoute>} />
                <Route path="/career-assessment" element={<ProtectedRoute><CareerAssessment /></ProtectedRoute>} />
                <Route path="/career/assessment" element={<ProtectedRoute><CareerAssessment /></ProtectedRoute>} />
                <Route path="/arena" element={<ProtectedRoute><ArenaDashboard /></ProtectedRoute>} />
                <Route path="/practice" element={<ProtectedRoute><PracticeHub /></ProtectedRoute>} />
                <Route path="/learning" element={<ProtectedRoute><LearningPlatform /></ProtectedRoute>} />
                <Route path="/learn" element={<Navigate to="/learning" replace />} />
                <Route path="/roadmaps" element={<Navigate to="/learning?tab=roadmaps" replace />} />
                <Route path="/sql" element={<Navigate to="/learning/sql-l1-fundamentals" replace />} />
                <Route path="/sql-playground" element={<Navigate to="/learning/sql-l1-fundamentals" replace />} />
                <Route path="/improve" element={<Navigate to="/resume" replace />} />
                <Route path="/placement" element={<Navigate to="/company" replace />} />
                <Route path="/learning/:topicId" element={<ProtectedRoute><TopicDetails /></ProtectedRoute>} />
                <Route path="/patterns/:patternId" element={<ProtectedRoute><PatternPage /></ProtectedRoute>} />
                <Route path="/company" element={<ProtectedRoute><CompanyList /></ProtectedRoute>} />
                <Route path="/company-preparation" element={<ProtectedRoute><CompanyList /></ProtectedRoute>} />
                <Route path="/company/:name" element={<ProtectedRoute><CompanyDetails /></ProtectedRoute>} />
                <Route path="/advisor" element={<ProtectedRoute><CareerAdvisor /></ProtectedRoute>} />
                <Route path="/career-advisor" element={<ProtectedRoute><CareerAdvisor /></ProtectedRoute>} />
                <Route path="/arena/:id" element={<ProtectedRoute><Arena /></ProtectedRoute>} />
                <Route path="/aptitude" element={<ProtectedRoute><Aptitude /></ProtectedRoute>} />
                <Route path="/aptitude/:topicId" element={<ProtectedRoute><TopicLearningPage /></ProtectedRoute>} />
                <Route path="/reasoning" element={<ProtectedRoute><Aptitude /></ProtectedRoute>} />
                <Route path="/reasoning/:topicId" element={<ProtectedRoute><TopicLearningPage /></ProtectedRoute>} />
                
                {/* Assessment Platform Routes */}
                <Route path="/assessment" element={<ProtectedRoute><AssessmentDashboard /></ProtectedRoute>} />
                <Route path="/assessment/history" element={<ProtectedRoute><AssessmentHistory /></ProtectedRoute>} />
                <Route path="/assessment/test/:id" element={<ProtectedRoute><AssessmentTest /></ProtectedRoute>} />
                <Route path="/assessment/result/:id" element={<ProtectedRoute><AssessmentResult /></ProtectedRoute>} />
                <Route path="/assessment/:patternId" element={<ProtectedRoute><AssessmentDashboard /></ProtectedRoute>} />

                {/* 404 Fallback Catch-All Route */}
                <Route
                  path="*"
                  element={
                    <div className="min-h-[50vh] flex flex-col items-center justify-center py-16 text-center">
                      <EmptyState
                        title="Page Not Found (404)"
                        description="The destination you requested does not exist or has been moved."
                        action={
                          <Button onClick={() => window.location.href = '/dashboard'} variant="primary">
                            Return to Dashboard
                          </Button>
                        }
                      />
                    </div>
                  }
                />
              </Routes>
            </Suspense>
          </GlobalLayout>
        </BrowserRouter>
      </ToastProvider>
    </ErrorBoundary>
  );
}

export default App;