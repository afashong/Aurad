import { useEffect, useState } from 'react';
import {
  Users, UserPlus, Search, Shield, ShieldCheck, ShieldAlert,
  CheckCircle, XCircle, RefreshCw, Trash2, KeyRound,
} from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { userService, CreateUserRequest } from '../../../services/user.service';
import { User } from '../../../types/auth';

const roleIcon: Record<string, JSX.Element> = {
  super_admin: <ShieldAlert className="w-4 h-4 text-[#E31E24]" />,
  audit_head: <ShieldCheck className="w-4 h-4 text-[#FDB71A]" />,
  auditor: <Shield className="w-4 h-4 text-[#003087]" />,
};

const roleLabel: Record<string, string> = {
  super_admin: 'Super Admin',
  audit_head: 'Audit Head',
  auditor: 'Auditor',
};

const EMPTY_FORM: CreateUserRequest = {
  username: '', email: '', password: '',
  firstName: '', lastName: '',
  role: 'auditor', department: '',
};

export const UserManagementPage = () => {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<CreateUserRequest>(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState('');
  const [actionMsg, setActionMsg] = useState('');

  const load = () => {
    setLoading(true);
    userService.getUsers({ role: roleFilter || undefined, limit: 100 })
      .then((res) => setUsers(res.data?.users ?? []))
      .catch(() => setUsers([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, [roleFilter]);

  const flash = (msg: string) => {
    setActionMsg(msg);
    setTimeout(() => setActionMsg(''), 3000);
  };

  const handleToggleActive = async (u: User) => {
    const fn = u.isActive ? userService.deactivateUser : userService.activateUser;
    await fn(u.id);
    flash(`${u.username} ${u.isActive ? 'deactivated' : 'activated'}`);
    load();
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    setSubmitting(true);
    const res = await userService.createUser(form);
    setSubmitting(false);
    if (res.error) { setFormError(res.error); return; }
    setShowForm(false);
    setForm(EMPTY_FORM);
    flash('User created successfully');
    load();
  };

  const filtered = users.filter((u) =>
    !search ||
    u.username?.toLowerCase().includes(search.toLowerCase()) ||
    u.email?.toLowerCase().includes(search.toLowerCase()) ||
    u.firstName?.toLowerCase().includes(search.toLowerCase()) ||
    u.lastName?.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-xl bg-[#003087]/10 flex items-center justify-center">
            <Users className="w-6 h-6 text-[#003087]" />
          </div>
          <div>
            <h1 className="text-3xl font-bold text-[#003087]">User Management</h1>
            <p className="text-sm text-muted-foreground">Super Admin only — create, activate, and manage user accounts</p>
          </div>
        </div>
        <div className="flex items-center gap-2 mt-3">
          <Badge className="bg-[#E31E24]">Super Admin Only</Badge>
          <Badge variant="outline" className="border-[#003087] text-[#003087]">{users.length} Users</Badge>
        </div>
      </div>

      {/* Flash message */}
      {actionMsg && (
        <div className="mb-4 px-4 py-2 bg-[#00A651]/10 border border-[#00A651]/30 text-[#00A651] rounded-lg text-sm">
          {actionMsg}
        </div>
      )}

      {/* Toolbar */}
      <div className="flex items-center gap-3 mb-6 flex-wrap">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <Input
            placeholder="Search users…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="border border-gray-200 rounded-md px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-[#003087]/30"
        >
          <option value="">All Roles</option>
          <option value="auditor">Auditor</option>
          <option value="audit_head">Audit Head</option>
          <option value="super_admin">Super Admin</option>
        </select>
        <Button onClick={load} variant="outline" size="icon">
          <RefreshCw className="w-4 h-4" />
        </Button>
        <Button className="bg-[#003087] text-white" onClick={() => setShowForm(true)}>
          <UserPlus className="w-4 h-4 mr-2" /> Add User
        </Button>
      </div>

      {/* Create user form */}
      {showForm && (
        <div className="bg-white border-2 border-[#003087]/20 rounded-xl p-6 mb-6 shadow-sm">
          <h2 className="text-lg font-semibold text-[#003087] mb-4">New User</h2>
          <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">First Name *</label>
              <Input required value={form.firstName} onChange={(e) => setForm({ ...form, firstName: e.target.value })} />
            </div>
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Last Name *</label>
              <Input required value={form.lastName} onChange={(e) => setForm({ ...form, lastName: e.target.value })} />
            </div>
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Username *</label>
              <Input required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </div>
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Email *</label>
              <Input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Password *</label>
              <Input required type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Department</label>
              <Input value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
            </div>
            <div className="md:col-span-2">
              <label className="text-xs text-muted-foreground mb-1 block">Role *</label>
              <select
                required
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value as any })}
                className="w-full border border-gray-200 rounded-md px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-[#003087]/30"
              >
                <option value="auditor">Auditor</option>
                <option value="audit_head">Audit Head</option>
                <option value="super_admin">Super Admin</option>
              </select>
            </div>
            {formError && (
              <div className="md:col-span-2 text-sm text-[#E31E24]">{formError}</div>
            )}
            <div className="md:col-span-2 flex gap-2 justify-end">
              <Button type="button" variant="outline" onClick={() => { setShowForm(false); setForm(EMPTY_FORM); setFormError(''); }}>
                Cancel
              </Button>
              <Button type="submit" className="bg-[#003087] text-white" disabled={submitting}>
                {submitting ? 'Creating…' : 'Create User'}
              </Button>
            </div>
          </form>
        </div>
      )}

      {/* User table */}
      {loading ? (
        <div className="text-center py-16">
          <div className="w-8 h-8 border-4 border-[#003087] border-t-transparent rounded-full animate-spin mx-auto mb-2" />
          <p className="text-sm text-muted-foreground">Loading users…</p>
        </div>
      ) : (
        <div className="bg-white border border-gray-200 rounded-xl shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  {['User', 'Role', 'Department', 'Status', 'Actions'].map((h) => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-muted-foreground uppercase tracking-wide">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filtered.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="text-center py-12 text-muted-foreground">
                      No users found
                    </td>
                  </tr>
                ) : filtered.map((u) => (
                  <tr key={u.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-[#003087]/10 flex items-center justify-center text-[#003087] font-semibold text-xs">
                          {(u.firstName?.[0] ?? u.username?.[0] ?? '?').toUpperCase()}
                        </div>
                        <div>
                          <p className="font-medium text-[#003087]">
                            {u.firstName} {u.lastName}
                          </p>
                          <p className="text-xs text-muted-foreground">{u.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5">
                        {roleIcon[u.role ?? 'auditor']}
                        <span className="text-xs">{roleLabel[u.role ?? 'auditor']}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-muted-foreground">{u.department ?? '—'}</td>
                    <td className="px-4 py-3">
                      {u.isActive ? (
                        <div className="flex items-center gap-1 text-[#00A651]">
                          <CheckCircle className="w-3.5 h-3.5" /> <span className="text-xs">Active</span>
                        </div>
                      ) : (
                        <div className="flex items-center gap-1 text-gray-400">
                          <XCircle className="w-3.5 h-3.5" /> <span className="text-xs">Inactive</span>
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          className={u.isActive ? 'text-[#E31E24] hover:text-[#E31E24]' : 'text-[#00A651] hover:text-[#00A651]'}
                          onClick={() => handleToggleActive(u)}
                          title={u.isActive ? 'Deactivate' : 'Activate'}
                        >
                          {u.isActive ? <XCircle className="w-4 h-4" /> : <CheckCircle className="w-4 h-4" />}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-[#003087] hover:text-[#003087]"
                          title="Reset password"
                          onClick={async () => {
                            const pw = window.prompt(`New password for ${u.username}:`);
                            if (pw) { await userService.resetPassword(u.id, pw); flash('Password reset'); }
                          }}
                        >
                          <KeyRound className="w-4 h-4" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
