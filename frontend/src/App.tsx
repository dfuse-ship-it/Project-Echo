import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { Layout } from "./components/Layout";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { KnowledgeBasePage } from "./pages/KnowledgeBasePage";
import { UploadPage } from "./pages/UploadPage";
import { ChatPage } from "./pages/ChatPage";
import { TimelinePage } from "./pages/TimelinePage";
import { GraphPage } from "./pages/GraphPage";
import { InsightsPage } from "./pages/InsightsPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { UsersPage } from "./pages/UsersPage";
import { SettingsPage } from "./pages/SettingsPage";

const ProtectedShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#060B18] text-sky-400 text-sm">
        Initializing PROJECT ECHO...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <Layout>{children}</Layout>;
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedShell>
                <DashboardPage />
              </ProtectedShell>
            }
          />
          <Route
            path="/knowledge"
            element={
              <ProtectedShell>
                <KnowledgeBasePage />
              </ProtectedShell>
            }
          />
          <Route
            path="/upload"
            element={
              <ProtectedShell>
                <UploadPage />
              </ProtectedShell>
            }
          />
          <Route
            path="/chat"
            element={
              <ProtectedShell>
                <ChatPage />
              </ProtectedShell>
            }
          />
          <Route
            path="/timeline"
            element={
              <ProtectedShell>
                <TimelinePage />
              </ProtectedShell>
            }
          />
          <Route
            path="/graph"
            element={
              <ProtectedShell>
                <GraphPage />
              </ProtectedShell>
            }
          />
          <Route
            path="/insights"
            element={
              <ProtectedShell>
                <InsightsPage />
              </ProtectedShell>
            }
          />
          <Route
            path="/projects"
            element={
              <ProtectedShell>
                <ProjectsPage />
              </ProtectedShell>
            }
          />
          <Route
            path="/users"
            element={
              <ProtectedShell>
                <UsersPage />
              </ProtectedShell>
            }
          />
          <Route
            path="/settings"
            element={
              <ProtectedShell>
                <SettingsPage />
              </ProtectedShell>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
