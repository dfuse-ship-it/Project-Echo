import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { BrainCircuit, Building2, KeyRound, Lock, Mail, Shield, Sparkles, User as UserIcon } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../api/client";

const DEMO_ACCOUNTS = [
  { label: "Admin", email: "admin@echo.org", pass: "Admin@123", note: "Full org access" },
  { label: "Eng Manager", email: "manager@echo.org", pass: "Manager@123", note: "Engineering dept" },
  { label: "Employee", email: "employee@echo.org", pass: "Employee@123", note: "Restricted RBAC" },
  { label: "Finance Mgr", email: "finance@echo.org", pass: "Finance@123", note: "Finance dept" },
  { label: "Nova Labs", email: "nova@novalabs.org", pass: "Nova@123", note: "Isolated Org" },
];

export const LoginPage: React.FC = () => {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("admin@echo.org");
  const [password, setPassword] = useState("Admin@123");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [orgSlug, setOrgSlug] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({
          full_name: fullName,
          email,
          password,
          organization_name: orgSlug ? undefined : orgName || undefined,
          organization_slug: orgSlug || undefined,
          job_title: jobTitle || undefined,
        });
      }
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[#060B18] echo-grid-bg">
      <div className="w-full max-w-5xl grid lg:grid-cols-2 gap-6 items-stretch">
        {/* Brand & Value Panel */}
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          className="echo-surface echo-glow-border rounded-3xl p-8 flex flex-col justify-between"
        >
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/15 border border-blue-400/30 text-xs font-medium text-sky-300 mb-6">
              <Sparkles className="h-3.5 w-3.5" /> Enterprise Organizational Intelligence
            </div>
            <div className="flex items-center gap-3 mb-4">
              <div className="h-12 w-12 rounded-2xl bg-gradient-to-br from-blue-500 via-indigo-500 to-violet-600 flex items-center justify-center shadow-lg shadow-blue-500/30">
                <BrainCircuit className="h-7 w-7 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-extrabold tracking-tight text-white">PROJECT ECHO</h1>
                <p className="text-xs text-sky-400 font-medium">AI-Powered Organizational Memory System</p>
              </div>
            </div>
            <p className="text-sm text-slate-300 leading-relaxed mt-4">
              Centralize scattered meeting minutes, project reports, budgets, and technical specifications into a
              role-secured semantic knowledge graph. Ask questions by text or voice and trace every decision across
              time with verified source citations.
            </p>
          </div>

          <div className="mt-8 space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Quick Demo Role Credentials
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setMode("login");
                    setEmail(acc.email);
                    setPassword(acc.pass);
                    setError(null);
                  }}
                  className="text-left p-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-slate-800 hover:border-blue-500/40 transition"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-white">{acc.label}</span>
                    <span className="text-[10px] text-sky-400">{acc.note}</span>
                  </div>
                  <div className="text-[11px] font-mono text-slate-400 mt-0.5 truncate">{acc.email}</div>
                </button>
              ))}
            </div>
          </div>
        </motion.div>

        {/* Auth Form */}
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.05 }}
          className="echo-surface rounded-3xl p-8 flex flex-col justify-center"
        >
          <div className="flex gap-2 p-1 rounded-xl bg-slate-900/90 border border-slate-800 mb-6">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`flex-1 py-2 rounded-lg text-sm font-medium transition ${
                mode === "login"
                  ? "bg-blue-600 text-white shadow"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setEmail("");
                setPassword("");
                setError(null);
              }}
              className={`flex-1 py-2 rounded-lg text-sm font-medium transition ${
                mode === "register"
                  ? "bg-blue-600 text-white shadow"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Create Workspace / Join
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
                  <div className="relative">
                    <UserIcon className="h-4 w-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Jordan Blake"
                      className="w-full pl-10 pr-3 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-white focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">
                      New Organization Name
                    </label>
                    <div className="relative">
                      <Building2 className="h-4 w-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
                      <input
                        value={orgName}
                        onChange={(e) => setOrgName(e.target.value)}
                        placeholder="Acme Corp"
                        disabled={Boolean(orgSlug)}
                        className="w-full pl-10 pr-3 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-white disabled:opacity-50 focus:outline-none focus:border-blue-500"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">
                      Or Join Existing Slug
                    </label>
                    <input
                      value={orgSlug}
                      onChange={(e) => setOrgSlug(e.target.value)}
                      placeholder="apex-dynamics"
                      className="w-full px-3 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-white focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">Job Title (Optional)</label>
                  <input
                    value={jobTitle}
                    onChange={(e) => setJobTitle(e.target.value)}
                    placeholder="Product Operations Lead"
                    className="w-full px-3 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-white focus:outline-none focus:border-blue-500"
                  />
                </div>
              </>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Work Email</label>
              <div className="relative">
                <Mail className="h-4 w-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@organization.com"
                  className="w-full pl-10 pr-3 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-white focus:outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full pl-10 pr-3 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-white focus:outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 text-sm font-semibold text-white shadow-lg shadow-blue-600/25 flex items-center justify-center gap-2 transition disabled:opacity-60"
            >
              <KeyRound className="h-4 w-4" />
              {submitting ? "Authenticating..." : mode === "login" ? "Enter Organizational Memory" : "Create Account"}
            </button>
          </form>

          <div className="mt-6 pt-4 border-t border-slate-800/80 flex items-center gap-2 text-[11px] text-slate-400">
            <Shield className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
            <span>
              Backend-enforced JWT authentication, role-based access control, and organization-level data isolation.
            </span>
          </div>
        </motion.div>
      </div>
    </div>
  );
};
