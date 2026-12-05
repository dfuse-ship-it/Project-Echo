import React, { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  BrainCircuit,
  Building2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Database,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Network,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../api/client";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  roles?: Array<"ADMINISTRATOR" | "MANAGER" | "EMPLOYEE">;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/knowledge", label: "Knowledge Base", icon: Database },
  { to: "/upload", label: "Upload Documents", icon: UploadCloud },
  { to: "/chat", label: "AI Memory", icon: MessageSquareText },
  { to: "/timeline", label: "Historical Timeline", icon: Clock },
  { to: "/graph", label: "Knowledge Graph", icon: Network },
  { to: "/insights", label: "AI Insights", icon: Sparkles },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/users", label: "User Management", icon: ShieldCheck, roles: ["ADMINISTRATOR", "MANAGER"] },
  { to: "/settings", label: "Settings", icon: Settings },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [globalQuery, setGlobalQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [recentNotifs, setRecentNotifs] = useState<any[]>([]);

  const handleGlobalSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!globalQuery.trim()) return;
    setSearching(true);
    try {
      const res = await apiRequest<{ results: any[] }>("/search", {
        method: "POST",
        body: JSON.stringify({ query: globalQuery.trim(), top_k: 6 }),
      });
      setSearchResults(res.results);
    } catch {
      setSearchResults([]);
    } finally {
      setSearching(false);
    }
  };

  const toggleNotifications = async () => {
    const next = !notifOpen;
    setNotifOpen(next);
    if (next) {
      try {
        const dash = await apiRequest<{ recent_activity: any[] }>("/dashboard");
        setRecentNotifs(dash.recent_activity || []);
      } catch {
        setRecentNotifs([]);
      }
    }
  };

  const visibleNav = NAV_ITEMS.filter(
    (item) => !item.roles || (user && item.roles.includes(user.role))
  );

  const roleBadgeColor =
    user?.role === "ADMINISTRATOR"
      ? "bg-violet-500/20 text-violet-300 border-violet-500/30"
      : user?.role === "MANAGER"
      ? "bg-blue-500/20 text-sky-300 border-blue-500/30"
      : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";

  return (
    <div className="min-h-screen flex bg-[#060B18] echo-grid-bg text-slate-100">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col shrink-0 border-r border-slate-800/80 bg-[#080F20]/95 backdrop-blur-xl transition-all duration-200 ${
          collapsed ? "w-20" : "w-64"
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-slate-800/80">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-blue-500 via-indigo-500 to-violet-600 flex items-center justify-center shadow-lg shadow-blue-500/25 shrink-0">
              <BrainCircuit className="h-5 w-5 text-white" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="text-sm font-bold tracking-wide text-white">PROJECT ECHO</div>
                <div className="text-[10px] uppercase tracking-widest text-sky-400">
                  Org Memory AI
                </div>
              </div>
            )}
          </div>
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800/80 transition"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition ${
                    isActive
                      ? "bg-gradient-to-r from-blue-600/25 to-violet-600/15 text-white border border-blue-500/30 shadow-sm shadow-blue-500/10"
                      : "text-slate-400 hover:text-slate-100 hover:bg-slate-800/60"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0 text-sky-400" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800/80">
          {!collapsed && user && (
            <div className="mb-2 px-3 py-2 rounded-xl bg-slate-900/70 border border-slate-800/80">
              <div className="text-xs font-medium text-white truncate">{user.full_name}</div>
              <div className="text-[11px] text-slate-400 truncate">{user.department_name || "Organization"}</div>
              <span
                className={`mt-1.5 inline-block text-[10px] font-semibold px-2 py-0.5 rounded-full border ${roleBadgeColor}`}
              >
                {user.role}
              </span>
            </div>
          )}
          <button
            onClick={() => {
              logout();
              navigate("/login");
            }}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs font-medium text-slate-400 hover:text-rose-300 hover:bg-rose-500/10 transition"
          >
            <LogOut className="h-4 w-4" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 lg:hidden bg-black/70 backdrop-blur-sm flex"
          >
            <motion.div
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              className="w-72 bg-[#080F20] border-r border-slate-800 flex flex-col p-4"
            >
              <div className="flex items-center justify-between mb-6">
                <div className="flex items-center gap-2">
                  <BrainCircuit className="h-6 w-6 text-blue-400" />
                  <span className="font-bold text-white">PROJECT ECHO</span>
                </div>
                <button onClick={() => setMobileOpen(false)} className="text-slate-400 hover:text-white">
                  <X className="h-5 w-5" />
                </button>
              </div>
              <nav className="space-y-1 flex-1">
                {visibleNav.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      onClick={() => setMobileOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium ${
                          isActive
                            ? "bg-blue-600/20 text-white border border-blue-500/30"
                            : "text-slate-400 hover:text-white hover:bg-slate-800/60"
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 text-sky-400" />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </nav>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Content Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="h-16 px-4 lg:px-6 border-b border-slate-800/80 bg-[#080F20]/80 backdrop-blur-xl flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3 flex-1 max-w-2xl">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>

            <form onSubmit={handleGlobalSearch} className="relative flex-1">
              <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={globalQuery}
                onChange={(e) => setGlobalQuery(e.target.value)}
                placeholder="Semantic search across organizational memory..."
                className="w-full pl-10 pr-24 py-2 rounded-xl bg-slate-900/80 border border-slate-700/70 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500/70 focus:ring-1 focus:ring-blue-500/40"
              />
              <button
                type="submit"
                disabled={searching}
                className="absolute right-1.5 top-1/2 -translate-y-1/2 px-3 py-1 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-medium text-white transition"
              >
                {searching ? "..." : "Search"}
              </button>

              {searchResults !== null && (
                <div className="absolute left-0 right-0 top-12 rounded-2xl echo-surface p-3 shadow-2xl z-50 max-h-96 overflow-y-auto">
                  <div className="flex items-center justify-between mb-2 px-1">
                    <span className="text-xs font-semibold text-sky-400">
                      Semantic Results ({searchResults.length})
                    </span>
                    <button
                      type="button"
                      onClick={() => setSearchResults(null)}
                      className="text-xs text-slate-400 hover:text-white"
                    >
                      Close
                    </button>
                  </div>
                  {searchResults.length === 0 ? (
                    <p className="text-xs text-slate-400 px-1 py-2">
                      No matching authorized passages found.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {searchResults.map((hit) => (
                        <button
                          key={hit.chunk_id}
                          type="button"
                          onClick={() => {
                            setSearchResults(null);
                            navigate(`/knowledge?doc=${hit.document_id}`);
                          }}
                          className="w-full text-left p-2.5 rounded-xl bg-slate-900/70 hover:bg-slate-800/80 border border-slate-800 transition"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-white truncate">
                              {hit.document_title}
                            </span>
                            <span className="text-[10px] font-mono text-sky-400 shrink-0">
                              sim {(hit.similarity_score * 100).toFixed(0)}%
                            </span>
                          </div>
                          <p className="text-xs text-slate-400 mt-1 line-clamp-2">{hit.excerpt}</p>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </form>
          </div>

          <div className="flex items-center gap-3">
            {user && (
              <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900/80 border border-slate-800 text-xs">
                <Building2 className="h-3.5 w-3.5 text-violet-400" />
                <span className="text-slate-300 font-medium">{user.organization_name}</span>
              </div>
            )}

            <div className="relative">
              <button
                onClick={toggleNotifications}
                className="p-2 rounded-xl bg-slate-900/80 border border-slate-800 text-slate-300 hover:text-white hover:border-blue-500/40 transition"
                title="Recent Activity"
              >
                <Bell className="h-4 w-4" />
              </button>
              {notifOpen && (
                <div className="absolute right-0 top-12 w-80 rounded-2xl echo-surface p-3 shadow-2xl z-50">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold text-white flex items-center gap-1.5">
                      <Activity className="h-3.5 w-3.5 text-sky-400" /> Recent Activity
                    </span>
                    <button
                      onClick={() => setNotifOpen(false)}
                      className="text-xs text-slate-400 hover:text-white"
                    >
                      Close
                    </button>
                  </div>
                  <div className="space-y-1.5 max-h-72 overflow-y-auto">
                    {recentNotifs.length === 0 ? (
                      <p className="text-xs text-slate-400 py-2">No recent events recorded.</p>
                    ) : (
                      recentNotifs.map((n) => (
                        <div
                          key={n.id}
                          className="p-2 rounded-lg bg-slate-900/70 border border-slate-800/80 text-xs"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-medium text-slate-200">{n.action}</span>
                            <span
                              className={`text-[10px] px-1.5 py-0.5 rounded ${
                                n.status === "DENIED"
                                  ? "bg-rose-500/20 text-rose-300"
                                  : "bg-emerald-500/15 text-emerald-300"
                              }`}
                            >
                              {n.status}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-400 mt-0.5">{n.user_name}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {user && (
              <button
                onClick={() => navigate("/settings")}
                className="flex items-center gap-2.5 pl-2 pr-3 py-1.5 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-blue-500/40 transition"
              >
                <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center text-xs font-bold text-white">
                  {user.full_name.slice(0, 2).toUpperCase()}
                </div>
                <div className="hidden sm:block text-left">
                  <div className="text-xs font-medium text-white leading-none">{user.full_name}</div>
                  <div className="text-[10px] text-sky-400 mt-0.5">{user.role}</div>
                </div>
              </button>
            )}
          </div>
        </header>

        {/* Page Viewport */}
        <main className="flex-1 p-4 lg:p-6 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
};
