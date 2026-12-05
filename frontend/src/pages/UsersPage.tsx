import React, { useEffect, useState } from "react";
import { Building, Lock, Plus, ShieldCheck, Trash2, UserPlus } from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Department, DocumentItem, Project, User } from "../types";

export const UsersPage: React.FC = () => {
  const { user: me } = useAuth();
  const isAdmin = me?.role === "ADMINISTRATOR";

  const [users, setUsers] = useState<User[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [permissions, setPermissions] = useState<any[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  // Create user form
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("EMPLOYEE");
  const [deptId, setDeptId] = useState("");

  // Create dept
  const [newDept, setNewDept] = useState("");

  // Create permission policy
  const [permDocId, setPermDocId] = useState("");
  const [permProjId, setPermProjId] = useState("");
  const [permUserId, setPermUserId] = useState("");
  const [permDeptId, setPermDeptId] = useState("");
  const [permRole, setPermRole] = useState("");

  const loadAll = async () => {
    const [u, d, p, docsRes, prjs] = await Promise.all([
      apiRequest<User[]>("/users"),
      apiRequest<Department[]>("/departments"),
      apiRequest<any[]>("/permissions"),
      apiRequest<DocumentItem[]>("/documents"),
      apiRequest<Project[]>("/projects"),
    ]);
    setUsers(u);
    setDepartments(d);
    setPermissions(p);
    setDocs(docsRes);
    setProjects(prjs);
  };

  useEffect(() => {
    loadAll().catch((e) => setMsg(e.message));
  }, []);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/users", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          email,
          password,
          role,
          department_id: deptId || null,
        }),
      });
      setFullName("");
      setEmail("");
      setPassword("");
      setMsg("User created successfully");
      await loadAll();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to create user");
    }
  };

  const handleRoleChange = async (userId: string, newRole: string) => {
    try {
      await apiRequest(`/users/${userId}`, {
        method: "PATCH",
        body: JSON.stringify({ role: newRole }),
      });
      setMsg("Role updated");
      await loadAll();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Update failed");
    }
  };

  const handleCreateDept = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/departments", {
        method: "POST",
        body: JSON.stringify({ name: newDept }),
      });
      setNewDept("");
      setMsg("Department created");
      await loadAll();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to create department");
    }
  };

  const handleCreatePermission = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/permissions", {
        method: "POST",
        body: JSON.stringify({
          document_id: permDocId || null,
          project_id: permProjId || null,
          user_id: permUserId || null,
          department_id: permDeptId || null,
          role: permRole || null,
          can_view: true,
        }),
      });
      setMsg("Access grant policy created");
      await loadAll();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to create permission");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <ShieldCheck className="h-6 w-6 text-violet-400" /> Users & Role-Based Permissions
        </h1>
        <p className="text-sm text-slate-400">
          Manage organizational users, departments, and document-level access policies enforced in the backend.
        </p>
      </div>

      {msg && (
        <div className="px-4 py-2.5 rounded-xl bg-blue-500/15 border border-blue-500/30 text-xs text-sky-200 flex justify-between">
          <span>{msg}</span>
          <button onClick={() => setMsg(null)}>Dismiss</button>
        </div>
      )}

      {/* Users Table + Create User */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 echo-surface rounded-2xl p-5 overflow-x-auto">
          <h2 className="text-sm font-semibold text-white mb-4">Organization Directory ({users.length})</h2>
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-2">User</th>
                <th className="pb-2">Department</th>
                <th className="pb-2">Role</th>
                <th className="pb-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-3">
                    <div className="font-semibold text-white">{u.full_name}</div>
                    <div className="text-[11px] text-slate-400">{u.email}</div>
                  </td>
                  <td className="py-3 text-slate-300">{u.department_name || "—"}</td>
                  <td className="py-3">
                    {isAdmin ? (
                      <select
                        value={u.role}
                        onChange={(e) => handleRoleChange(u.id, e.target.value)}
                        className="px-2 py-1 rounded-lg bg-slate-900 border border-slate-700 text-xs text-sky-300"
                      >
                        <option value="ADMINISTRATOR">ADMINISTRATOR</option>
                        <option value="MANAGER">MANAGER</option>
                        <option value="EMPLOYEE">EMPLOYEE</option>
                      </select>
                    ) : (
                      <span className="px-2 py-0.5 rounded bg-slate-800 text-sky-300">{u.role}</span>
                    )}
                  </td>
                  <td className="py-3">
                    <span className="text-emerald-400 font-mono">{u.is_active ? "ACTIVE" : "INACTIVE"}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="lg:col-span-4 space-y-4">
          {isAdmin && (
            <form onSubmit={handleCreateUser} className="echo-surface rounded-2xl p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <UserPlus className="h-4 w-4 text-sky-400" /> Add Team Member
              </h3>
              <input
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Full Name"
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
              />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Email"
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
              />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Temporary Password (min 6 chars)"
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
              />
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
                >
                  <option value="EMPLOYEE">EMPLOYEE</option>
                  <option value="MANAGER">MANAGER</option>
                  <option value="ADMINISTRATOR">ADMINISTRATOR</option>
                </select>
                <select
                  value={deptId}
                  onChange={(e) => setDeptId(e.target.value)}
                  className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
                >
                  <option value="">Department</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </div>
              <button
                type="submit"
                className="w-full py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white"
              >
                Create User
              </button>
            </form>
          )}

          <div className="echo-surface rounded-2xl p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Building className="h-4 w-4 text-violet-400" /> Departments
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {departments.map((d) => (
                <span key={d.id} className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-200">
                  {d.name}
                </span>
              ))}
            </div>
            {isAdmin && (
              <form onSubmit={handleCreateDept} className="flex gap-2 pt-2">
                <input
                  required
                  value={newDept}
                  onChange={(e) => setNewDept(e.target.value)}
                  placeholder="New Department Name"
                  className="flex-1 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
                />
                <button
                  type="submit"
                  className="px-3 py-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-xs font-semibold text-white flex items-center gap-1"
                >
                  <Plus className="h-3.5 w-3.5" /> Add
                </button>
              </form>
            )}
          </div>
        </div>
      </div>

      {/* Granular Document / Project Permissions */}
      <div className="echo-surface rounded-2xl p-5 space-y-4">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Lock className="h-4 w-4 text-sky-400" /> Document & Project Access Grants
        </h2>

        {isAdmin && (
          <form onSubmit={handleCreatePermission} className="grid sm:grid-cols-2 lg:grid-cols-6 gap-2.5">
            <select
              value={permDocId}
              onChange={(e) => setPermDocId(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="">Document (optional)</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title}
                </option>
              ))}
            </select>
            <select
              value={permProjId}
              onChange={(e) => setPermProjId(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="">Project (optional)</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <select
              value={permUserId}
              onChange={(e) => setPermUserId(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="">Grant to User</option>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name}
                </option>
              ))}
            </select>
            <select
              value={permDeptId}
              onChange={(e) => setPermDeptId(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="">Or Department</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
            <select
              value={permRole}
              onChange={(e) => setPermRole(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="">Or Role</option>
              <option value="EMPLOYEE">EMPLOYEE</option>
              <option value="MANAGER">MANAGER</option>
            </select>
            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white"
            >
              Grant View Access
            </button>
          </form>
        )}

        <div className="space-y-2">
          {permissions.length === 0 ? (
            <p className="text-xs text-slate-400">
              No custom override policies configured. Default access policies (ORG_WIDE, DEPARTMENT, PROJECT, RESTRICTED) apply.
            </p>
          ) : (
            permissions.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-slate-900/80 border border-slate-800 text-xs"
              >
                <div>
                  <span className="text-sky-300 font-semibold">
                    {p.document_title || p.project_name}
                  </span>{" "}
                  → accessible by{" "}
                  <span className="text-white font-medium">
                    {p.user_name || p.department_name || p.role}
                  </span>
                </div>
                {isAdmin && (
                  <button
                    onClick={async () => {
                      await apiRequest(`/permissions/${p.id}`, { method: "DELETE" });
                      await loadAll();
                    }}
                    className="text-slate-400 hover:text-rose-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
