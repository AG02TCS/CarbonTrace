"use client";

import React, { useState, useEffect } from "react";
import { useAuth, UserRole } from "../context/AuthContext";
import { Shield, X, Sparkles, Trash2 } from "./Icons";
import { parseApiError } from "../utils/errorUtils";

interface AdminUser {
  user_id: string;
  name: string;
  email: string;
  role: UserRole;
  org_id: string;
  org_name: string;
  created_at: string;
}

interface OrgStats {
  org_id: string;
  org_name: string;
  user_count: number;
  package_count: number;
}

interface SystemStats {
  total_users: number;
  total_organizations: number;
  total_packages: number;
  organizations: OrgStats[];
}

interface AdminConsoleModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export default function AdminConsoleModal({ isOpen, onClose }: AdminConsoleModalProps) {
  const { authFetch, user } = useAuth();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [stats, setStats] = useState<SystemStats | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [successMsg, setSuccessMsg] = useState<string>("");

  // Create user form state
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("Compliance Officer");
  const [newOrgName, setNewOrgName] = useState("");

  // Delete user state
  const [userToDelete, setUserToDelete] = useState<AdminUser | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);

  const fetchData = async () => {
    setLoading(true);
    setErrorMsg("");
    try {
      const [usersRes, statsRes] = await Promise.all([
        authFetch(`${BACKEND_URL}/api/admin/users`),
        authFetch(`${BACKEND_URL}/api/admin/stats`),
      ]);

      if (!usersRes.ok || !statsRes.ok) {
        throw new Error("Failed to load admin management data. Ensure you have Admin role.");
      }

      const usersData = await usersRes.json();
      const statsData = await statsRes.json();

      setUsers(usersData);
      setStats(statsData);
    } catch (err: any) {
      setErrorMsg(parseApiError(err, "Failed to load admin console."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen && user?.role === "Admin") {
      fetchData();
    }
  }, [isOpen, user]);

  if (!isOpen || user?.role !== "Admin") return null;

  const handleToggleRole = async (targetUser: AdminUser) => {
    const updatedRole: UserRole = targetUser.role === "Admin" ? "Compliance Officer" : "Admin";
    setErrorMsg("");
    setSuccessMsg("");
    try {
      const res = await authFetch(`${BACKEND_URL}/api/admin/users/${targetUser.user_id}/role`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: targetUser.user_id,
          new_role: updatedRole,
        }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Failed to update role." }));
        throw new Error(parseApiError(err, "Failed to update role."));
      }

      setSuccessMsg(`Successfully updated ${targetUser.name}'s role to ${updatedRole}.`);
      fetchData();
    } catch (err: any) {
      setErrorMsg(parseApiError(err, "Failed to update user role."));
    }
  };

  const handleDeleteUser = async (targetUser: AdminUser) => {
    setErrorMsg("");
    setSuccessMsg("");
    setIsDeleting(true);
    try {
      const res = await authFetch(`${BACKEND_URL}/api/admin/users/${targetUser.user_id}`, {
        method: "DELETE",
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Failed to delete user." }));
        throw new Error(parseApiError(err, "Failed to delete user."));
      }

      const resData = await res.json().catch(() => ({}));
      setSuccessMsg(resData.message || `User '${targetUser.name}' (${targetUser.email}) was successfully deleted.`);
      setUserToDelete(null);
      fetchData();
    } catch (err: any) {
      setErrorMsg(parseApiError(err, "Failed to delete user."));
    } finally {
      setIsDeleting(false);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");

    if (!newPassword || newPassword.length < 6) {
      setErrorMsg("Password must be at least 6 characters long.");
      return;
    }

    try {
      const res = await authFetch(`${BACKEND_URL}/api/admin/users`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newName,
          email: newEmail,
          password: newPassword,
          role: newRole,
          organization_name: newOrgName || user?.org_name,
        }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Failed to create user." }));
        throw new Error(parseApiError(err, "Failed to create user."));
      }

      setSuccessMsg(`User '${newName}' created successfully with role '${newRole}'.`);
      setNewName("");
      setNewEmail("");
      setNewPassword("");
      setNewOrgName("");
      setShowCreateForm(false);
      fetchData();
    } catch (err: any) {
      setErrorMsg(parseApiError(err, "Failed to create user."));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <div className="bg-white border border-slate-200 rounded-3xl max-w-4xl w-full p-6 shadow-2xl relative max-h-[90vh] overflow-y-auto text-slate-900">
        {/* Close Button */}
        <button
          onClick={onClose}
          className="absolute top-5 right-5 text-slate-400 hover:text-slate-700 p-2 rounded-full hover:bg-slate-100 transition-all cursor-pointer"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Modal Header */}
        <div className="flex items-center space-x-3 mb-5">
          <div className="p-3 bg-gradient-to-tr from-purple-600 to-indigo-600 text-white rounded-2xl shadow-md shadow-purple-500/20">
            <Shield className="w-6 h-6 text-white" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-lg font-black text-slate-900 tracking-tight">
                Admin Control Console
              </h2>
              <span className="bg-purple-50 text-purple-700 text-[10px] font-black px-2.5 py-0.5 rounded-full uppercase tracking-wider border border-purple-200">
                Admin Access
              </span>
            </div>
            <p className="text-xs font-medium text-slate-500 mt-0.5">
              Manage organization users, role permissions (RBAC), and compliance package stats
            </p>
          </div>
        </div>

        {/* Messages */}
        {errorMsg && (
          <div className="mb-4 bg-rose-50/90 border border-rose-200/90 text-rose-800 p-3.5 rounded-2xl text-xs font-semibold shadow-xs">
            <div className="flex items-start gap-2.5">
              <span className="text-base leading-none mt-0.5">⚠️</span>
              <div className="flex-1 space-y-1">
                <p className="font-extrabold text-rose-900 text-xs">Action Required</p>
                {errorMsg.includes(" • ") ? (
                  <ul className="list-disc list-inside space-y-1 text-[11px] font-medium text-rose-800">
                    {errorMsg.split(" • ").map((msg, i) => (
                      <li key={i} className="leading-snug">{msg}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-[11px] font-medium leading-relaxed text-rose-800">{errorMsg}</p>
                )}
              </div>
            </div>
          </div>
        )}
        {successMsg && (
          <div className="mb-4 bg-emerald-50 border border-emerald-200 text-emerald-700 px-4 py-2.5 rounded-2xl text-xs font-semibold">
            ✅ {successMsg}
          </div>
        )}

        {/* System Summary KPI Cards */}
        {stats && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-6">
            <div className="bg-slate-50 border border-slate-200 p-4 rounded-2xl">
              <span className="text-[10px] font-black uppercase tracking-wider text-slate-500">
                Total Registered Users
              </span>
              <p className="text-2xl font-black text-slate-900 mt-1">{stats.total_users}</p>
            </div>
            <div className="bg-slate-50 border border-slate-200 p-4 rounded-2xl">
              <span className="text-[10px] font-black uppercase tracking-wider text-slate-500">
                Active Organizations
              </span>
              <p className="text-2xl font-black text-slate-900 mt-1">{stats.total_organizations}</p>
            </div>
            <div className="bg-slate-50 border border-slate-200 p-4 rounded-2xl">
              <span className="text-[10px] font-black uppercase tracking-wider text-slate-500">
                Total Uploaded Packages
              </span>
              <p className="text-2xl font-black text-slate-900 mt-1">{stats.total_packages}</p>
            </div>
          </div>
        )}

        {/* Action Header */}
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-black text-slate-900">User Management</h3>
          <button
            onClick={() => setShowCreateForm(!showCreateForm)}
            className="bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold px-3 py-1.5 rounded-xl shadow-xs transition-all cursor-pointer"
          >
            {showCreateForm ? "Cancel" : "+ Add New User"}
          </button>
        </div>

        {/* Create User Form */}
        {showCreateForm && (
          <form onSubmit={handleCreateUser} className="mb-6 p-4 bg-slate-50 border border-slate-200 rounded-2xl space-y-3">
            <h4 className="text-xs font-black text-slate-900 uppercase tracking-wider">Create New User Account</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <input
                type="text"
                placeholder="Full Name"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-900 shadow-xs"
              />
              <input
                type="email"
                placeholder="Work Email"
                required
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-900 shadow-xs"
              />
              <input
                type="password"
                placeholder="Password (min. 6 chars)"
                required
                minLength={6}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-900 shadow-xs"
              />
              <input
                type="text"
                placeholder="Organization Name"
                value={newOrgName}
                onChange={(e) => setNewOrgName(e.target.value)}
                className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-900 shadow-xs"
              />
            </div>
            <div className="flex items-center space-x-3">
              <label className="text-xs font-bold text-slate-600">Role:</label>
              <select
                value={newRole}
                onChange={(e) => setNewRole(e.target.value as UserRole)}
                className="bg-white border border-slate-300 rounded-xl px-3 py-1 text-xs font-bold text-slate-900"
              >
                <option value="Compliance Officer">Compliance Officer</option>
                <option value="Admin">Admin</option>
              </select>
              <button
                type="submit"
                className="bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-1 rounded-xl text-xs font-black shadow-xs cursor-pointer ml-auto"
              >
                Save User
              </button>
            </div>
          </form>
        )}

        {/* User List Table */}
        <div className="overflow-x-auto border border-slate-200 rounded-2xl shadow-xs">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-600 text-[10px] font-black uppercase tracking-wider border-b border-slate-200">
                <th className="p-3">User</th>
                <th className="p-3">Email</th>
                <th className="p-3">Organization</th>
                <th className="p-3">Role</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white text-xs font-medium text-slate-800">
              {loading ? (
                <tr>
                  <td colSpan={5} className="p-6 text-center text-slate-500 font-bold">
                    Loading users...
                  </td>
                </tr>
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={5} className="p-6 text-center text-slate-500 font-bold">
                    No users registered.
                  </td>
                </tr>
              ) : (
                users.map((u) => (
                  <tr key={u.user_id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="p-3 font-bold text-slate-900">{u.name}</td>
                    <td className="p-3 text-slate-600">{u.email}</td>
                    <td className="p-3 text-slate-700">{u.org_name}</td>
                    <td className="p-3">
                      <span
                        className={`inline-block px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider border ${
                          u.role === "Admin"
                            ? "bg-purple-50 text-purple-700 border-purple-200"
                            : "bg-blue-50 text-blue-700 border-blue-200"
                        }`}
                      >
                        {u.role}
                      </span>
                    </td>
                    <td className="p-3 text-right">
                      {u.user_id === user.user_id ? (
                        <span className="text-[10px] text-slate-400 font-bold italic">Current User</span>
                      ) : (
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => handleToggleRole(u)}
                            className={`px-2.5 py-1 rounded-xl text-[10px] font-bold cursor-pointer border transition-all ${
                              u.role === "Admin"
                                ? "bg-slate-100 hover:bg-slate-200 text-slate-700 border-slate-200"
                                : "bg-purple-50 hover:bg-purple-100 text-purple-700 border-purple-200"
                            }`}
                          >
                            {u.role === "Admin" ? "Demote to Officer" : "Promote to Admin"}
                          </button>

                          <button
                            onClick={() => setUserToDelete(u)}
                            className="px-2.5 py-1 rounded-xl text-[10px] font-bold cursor-pointer border bg-rose-50 hover:bg-rose-100 text-rose-700 border-rose-200 flex items-center gap-1 transition-all shadow-xs"
                            title={`Delete user ${u.name}`}
                          >
                            <Trash2 className="w-3 h-3" />
                            <span>Delete</span>
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Delete User Confirmation Dialog */}
      {userToDelete && (
        <div 
          className="fixed inset-0 z-60 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4 animate-in fade-in duration-150"
          onClick={() => setUserToDelete(null)}
        >
          <div 
            className="bg-white border border-slate-200 rounded-3xl max-w-sm w-full p-6 shadow-2xl relative text-slate-900 animate-in zoom-in-95 duration-150"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center space-x-3 mb-4">
              <div className="p-2.5 bg-rose-100 text-rose-700 rounded-2xl">
                <Trash2 className="w-5 h-5 text-rose-600" />
              </div>
              <div>
                <h3 className="text-base font-black text-slate-900">Delete User Account</h3>
                <p className="text-xs text-slate-500 font-medium">Permanent deletion</p>
              </div>
            </div>

            <p className="text-xs text-slate-600 leading-relaxed mb-5">
              Are you sure you want to permanently delete user <strong className="text-slate-900">{userToDelete.name}</strong> (<span className="text-slate-700 font-mono text-[11px]">{userToDelete.email}</span>)? This user will lose all access immediately.
            </p>

            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => setUserToDelete(null)}
                disabled={isDeleting}
                className="px-3.5 py-2 rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-100 text-xs font-bold transition-all cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleDeleteUser(userToDelete)}
                disabled={isDeleting}
                className="px-4 py-2 rounded-xl bg-gradient-to-r from-rose-600 to-red-600 hover:from-rose-700 hover:to-red-700 text-white text-xs font-black shadow-md shadow-rose-600/20 transition-all cursor-pointer flex items-center gap-1.5 disabled:opacity-50"
              >
                {isDeleting ? (
                  <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                ) : (
                  <Trash2 className="w-3.5 h-3.5" />
                )}
                <span>{isDeleting ? "Deleting..." : "Confirm Delete"}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
