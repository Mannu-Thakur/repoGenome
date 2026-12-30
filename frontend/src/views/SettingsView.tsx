import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  User,
  Key,
  Building2,
  LogOut,
  Plus,
  Trash2,
  Copy,
  Check,
  AlertCircle,
  Users,
  ShieldCheck,
  FolderKanban
} from 'lucide-react';
import useAppStore from '../store/useAppStore';
import {
  AuthUser,
  CreatedApiKey,
  ApiKeyItem,
  OrganizationItem,
  OrgMemberItem,
  ProjectItem,
  registerUser,
  loginUser,
  logoutUser,
  getMe,
  updateProfile,
  listApiKeys,
  createApiKey,
  revokeApiKey,
  listOrganizations,
  createOrganization,
  listOrgMembers,
  inviteOrgMember,
  removeOrgMember,
  listOrgProjects,
  createOrgProject,
  deleteOrgProject
} from '../api/auth';

const SettingsView: React.FC = () => {
  const token = useAppStore((state) => state.token);
  const setToken = useAppStore((state) => state.setToken);

  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [authLoading, setAuthLoading] = useState(false);

  const [user, setUser] = useState<AuthUser | null>(null);
  const [profileName, setProfileName] = useState('');
  const [apiKeys, setApiKeys] = useState<ApiKeyItem[]>([]);
  const [newlyCreatedKey, setNewlyCreatedKey] = useState<CreatedApiKey | null>(null);
  const [creatingKey, setCreatingKey] = useState(false);
  const orgRequest = useRef(0);
  const [copiedKey, setCopiedKey] = useState(false);

  const [orgs, setOrgs] = useState<OrganizationItem[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [members, setMembers] = useState<OrgMemberItem[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [newOrgName, setNewOrgName] = useState('');
  const [newProjectName, setNewProjectName] = useState('');
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('member');

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const showSuccess = (msg: string) => {
    setErrorMsg(null);
    setSuccessMsg(msg);
    setTimeout(() => setSuccessMsg(null), 4000);
  };

  const loadAccountData = useCallback(async () => {
    if (!token) {
      setUser(null);
      setApiKeys([]);
      setOrgs([]);
      setSelectedOrgId(null);
      setMembers([]);
      setProjects([]);
      return;
    }
    const results = await Promise.allSettled([
      getMe().then(me => {
        setUser(me);
        setProfileName(me.full_name || '');
      }),
      listApiKeys().then(keys => setApiKeys(Array.isArray(keys) ? keys : [])),
      listOrganizations().then(list => {
        if (!Array.isArray(list)) throw new Error('Invalid organization list.');
        setOrgs(list);
        setSelectedOrgId(prev => list.some(o => o.id === prev) ? prev : list[0]?.id ?? null);
      })
    ]);
    const failure = results.find(result => result.status === 'rejected');
    if (failure) setErrorMsg(failure.reason?.message || 'Unable to load all account settings.');
  }, [token]);

  useEffect(() => {
    loadAccountData();
  }, [loadAccountData]);

  useEffect(() => {
    orgRequest.current++;
    setMembers([]);
    setProjects([]);
    setInviteEmail('');
    setInviteRole('member');
    setNewProjectName('');
    if (!token || !selectedOrgId) return;
    let mounted = true;
    listOrgMembers(selectedOrgId)
      .then((res) => {
        if (mounted && Array.isArray(res)) setMembers(res);
      })
      .catch((err: any) => {
        if (mounted) setErrorMsg(err?.message || 'Failed to load organization members.');
      });
    listOrgProjects(selectedOrgId)
      .then((res) => {
        if (mounted && Array.isArray(res)) setProjects(res);
      })
      .catch(() => {
        if (mounted) setErrorMsg("Failed to load projects.");
      });
    return () => { mounted = false; };
  }, [selectedOrgId, !!token]);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setAuthLoading(true);
    try {
      if (authMode === 'register') {
        if (!fullName.trim()) throw new Error('Enter your full name.');
        await registerUser({ email: email.trim(), password, full_name: fullName.trim() });
      }
      const tokens = await loginUser({ email: email.trim(), password });
      try {
        localStorage.setItem('refresh_token', tokens.refresh_token);
      } catch {
        // ignore storage errors
      }
      setToken(tokens.access_token);
      setEmail('');
      setPassword('');
      setFullName('');
      showSuccess(authMode === 'register' ? 'Account created and signed in.' : 'Signed in successfully.');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Authentication failed.');
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    try {
      const refreshToken = localStorage.getItem('refresh_token') || '';
      if (refreshToken) {
        void logoutUser(refreshToken).catch(() => {});
      }
      localStorage.removeItem('refresh_token');
    } catch {
      // ignore storage errors
    }
    setToken(null);
    setNewlyCreatedKey(null);
    showSuccess('Signed out.');
  };

  const handleUpdateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const updated = await updateProfile({ full_name: profileName.trim() });
      setUser(updated);
      showSuccess('Profile updated.');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to update profile.');
    }
  };

  const handleCreateApiKey = async () => {
    setErrorMsg(null);
    setCreatingKey(true);
    try {
      const created = await createApiKey();
      setCopiedKey(false);
      setNewlyCreatedKey(created);
      const refreshed = await listApiKeys();
      setApiKeys(Array.isArray(refreshed) ? refreshed : []);
      showSuccess('API key created. Copy it now—it will not be shown again.');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to create API key.');
    } finally {
      setCreatingKey(false);
    }
  };

  const handleRevokeKey = async (keyId: string) => {
    setErrorMsg(null);
    try {
      if (!window.confirm('Revoke this API key? Apps using it will lose access.')) return;
      await revokeApiKey(keyId);
      setNewlyCreatedKey(key => key?.id === keyId ? null : key);
      setApiKeys((prev) => prev.filter((k) => k.id !== keyId));
      showSuccess('API key revoked.');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to revoke API key.');
    }
  };

  const handleCopyKey = async () => {
    if (!newlyCreatedKey) return;
    try {
      await navigator.clipboard.writeText(newlyCreatedKey.raw_key);
    } catch {
      setErrorMsg('Clipboard unavailable. Select and copy the key manually.');
      return;
    }
    setCopiedKey(true);
    setTimeout(() => setCopiedKey(false), 2000);
  };

  const handleCreateOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOrgName.trim()) return;
    setErrorMsg(null);
    try {
      const created = await createOrganization({ name: newOrgName.trim() });
      setOrgs((prev) => [...prev, created]);
      setSelectedOrgId(created.id);
      setNewOrgName('');
      showSuccess(`Organization "${created.name}" created.`);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to create organization.');
    }
  };

  const handleInviteMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOrgId || !inviteEmail.trim()) return;
    const request = orgRequest.current;
    setErrorMsg(null);
    try {
      await inviteOrgMember(selectedOrgId, { email: inviteEmail.trim(), role: inviteRole });
      if (request !== orgRequest.current) return;
      setInviteEmail('');
      const refreshed = await listOrgMembers(selectedOrgId);
      if (request !== orgRequest.current) return;
      setMembers(Array.isArray(refreshed) ? refreshed : []);
      showSuccess('Member added to organization.');
    } catch (err: any) {
      if (request !== orgRequest.current) return;
      setErrorMsg(err?.message || 'Failed to add member.');
    }
  };

  const handleRemoveMember = async (userId: string) => {
    if (!selectedOrgId) return;
    const request = orgRequest.current;
    setErrorMsg(null);
    try {
      await removeOrgMember(selectedOrgId, userId);
      if (request !== orgRequest.current) return;
      setMembers((prev) => prev.filter((m) => m.user_id !== userId));
      showSuccess('Member removed.');
    } catch (err: any) {
      if (request !== orgRequest.current) return;
      setErrorMsg(err?.message || 'Failed to remove member.');
    }
  };

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOrgId || !newProjectName.trim()) return;
    const request = orgRequest.current;
    setErrorMsg(null);
    try {
      const created = await createOrgProject(selectedOrgId, { name: newProjectName.trim() });
      if (request !== orgRequest.current) return;
      setProjects((prev) => [created, ...prev]);
      setNewProjectName('');
      showSuccess(`Project "${created.name}" created.`);
    } catch (err: any) {
      if (request !== orgRequest.current) return;
      setErrorMsg(err?.message || 'Failed to create project.');
    }
  };

  const handleDeleteProject = async (projectId: string) => {
    if (!selectedOrgId) return;
    const request = orgRequest.current;
    setErrorMsg(null);
    try {
      await deleteOrgProject(selectedOrgId, projectId);
      const workspace = useAppStore.getState();
      workspace.setRepositories(workspace.repositories.filter(repo => repo.project_id !== projectId));
      if (request !== orgRequest.current) return;
      setProjects((prev) => prev.filter((p) => p.id !== projectId));
      showSuccess('Project deleted.');
    } catch (err: any) {
      if (request !== orgRequest.current) return;
      setErrorMsg(err?.message || 'Failed to delete project.');
    }
  };

  const selectedOrg = orgs.find((o) => o.id === selectedOrgId) || null;

  return (
    <div className="settings-view flex flex-col gap-6 animate-fade-in" style={{ width: '100%', maxWidth: 1120, margin: '0 auto' }}>
      <div className="section-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="section-title">Account & Workspace Settings</h1>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', marginTop: 4 }}>
            Authenticate your session, manage personal API keys, and administer organizations
          </p>
        </div>
        {token && (
          <button className="neo-btn" onClick={handleLogout} style={{ color: '#fb7185' }}>
            <LogOut style={{ width: 14, height: 14 }} />
            Sign Out
          </button>
        )}
      </div>

      {errorMsg && (
        <div className="glass-card" style={{ padding: '12px 16px', borderColor: 'rgba(244, 63, 94, 0.35)', color: '#fb7185', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
          <AlertCircle style={{ width: 16, height: 16, flexShrink: 0 }} />
          <span>{errorMsg}</span>
        </div>
      )}

      {successMsg && (
        <div className="glass-card" style={{ padding: '12px 16px', borderColor: 'rgba(52, 211, 153, 0.35)', color: '#34d399', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
          <ShieldCheck style={{ width: 16, height: 16, flexShrink: 0 }} />
          <span>{successMsg}</span>
        </div>
      )}

      {!token ? (
        <div className="glass-card" style={{ maxWidth: 460, margin: '24px auto', padding: 28, width: '100%' }}>
          <div style={{ display: 'flex', gap: 8, marginBottom: 20, background: 'rgba(0,0,0,0.2)', padding: 4, borderRadius: 'var(--radius-md)' }}>
            <button
              type="button"
              className={`filter-tab ${authMode === 'login' ? 'active' : ''}`}
              style={{ flex: 1 }}
              onClick={() => setAuthMode('login')}
            >
              Sign In
            </button>
            <button
              type="button"
              className={`filter-tab ${authMode === 'register' ? 'active' : ''}`}
              style={{ flex: 1 }}
              onClick={() => setAuthMode('register')}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleAuthSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {authMode === 'register' && (
              <div>
                <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }} htmlFor="settings-fullName">Full Name</label>
                <input
                  type="text"
                  required
                  className="glass-input"
                  style={{ width: '100%', padding: '10px 12px', fontSize: 13 }}
                  id="settings-fullName" autoComplete="name" maxLength={255} value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Alex Rivera"
                />
              </div>
            )}
            <div>
              <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }} htmlFor="settings-email">Email Address</label>
              <input
                type="email"
                required
                className="glass-input"
                style={{ width: '100%', padding: '10px 12px', fontSize: 13 }}
                id="settings-email" autoComplete="username" value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
              />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }} htmlFor="settings-password">Password</label>
              <input
                type="password"
                required
                className="glass-input"
                style={{ width: '100%', padding: '10px 12px', fontSize: 13 }}
                id="settings-password" autoComplete={authMode === 'register' ? 'new-password' : 'current-password'}
                minLength={authMode === 'register' ? 8 : undefined}
                maxLength={authMode === 'register' ? 128 : undefined} value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
              />
            </div>
            <button type="submit" disabled={authLoading} className="btn-primary" style={{ justifyContent: 'center', marginTop: 6 }}>
              {authLoading ? 'Submitting...' : authMode === 'login' ? 'Sign In' : 'Register & Sign In'}
            </button>
          </form>
        </div>
      ) : (
        <div className="responsive-grid-12" style={{ gap: 20 }}>
          {/* Left column: Profile & API Keys */}
          <div style={{ gridColumn: 'span 5', display: 'flex', flexDirection: 'column', gap: 20 }}>
            <div className="glass-card" style={{ padding: 20 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
                <User style={{ width: 16, height: 16, color: '#38bdf8' }} />
                <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>Profile</h2>
              </div>
              <form onSubmit={handleUpdateProfile} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <div>
                  <label style={{ display: 'block', fontSize: 11, color: 'var(--text-muted)', marginBottom: 4 }}>Email</label>
                  <div style={{ fontSize: 13, color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{user?.email || 'Loading...'}</div>
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }} htmlFor="settings-profileName">Display Name</label>
                  <input
                    type="text"
                    className="glass-input"
                    style={{ width: '100%', padding: '8px 12px', fontSize: 13 }}
                    required maxLength={255} id="settings-profileName" autoComplete="name" value={profileName}
                    onChange={(e) => setProfileName(e.target.value)}
                  />
                </div>
                <button type="submit" className="btn-primary" style={{ alignSelf: 'flex-start', fontSize: 12, padding: '7px 14px' }}>
                  Save Profile
                </button>
              </form>
            </div>

            <div className="glass-card" style={{ padding: 20 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Key style={{ width: 16, height: 16, color: '#c084fc' }} />
                  <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>API Keys</h2>
                </div>
                <button className="neo-btn" disabled={creatingKey} onClick={handleCreateApiKey} style={{ fontSize: 12, padding: '5px 10px', color: '#38bdf8' }}>
                  <Plus style={{ width: 13, height: 13 }} />
                  New Key
                </button>
              </div>

              {newlyCreatedKey && (
                <div style={{ padding: 12, marginBottom: 12, borderRadius: 'var(--radius-md)', background: 'rgba(16, 185, 129, 0.1)', border: '1px solid rgba(16, 185, 129, 0.3)' }}>
                  <div style={{ fontSize: 11, fontWeight: 600, color: '#34d399', marginBottom: 6 }}>Copy your new API key now:</div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <code style={{ flex: 1, fontSize: 11, wordBreak: 'break-all', color: 'var(--text-primary)' }}>{newlyCreatedKey.raw_key}</code>
                    <button onClick={handleCopyKey} className="icon-btn" title="Copy API key">
                      {copiedKey ? <Check style={{ width: 14, height: 14, color: '#34d399' }} /> : <Copy style={{ width: 14, height: 14 }} />}
                    </button>
                  </div>
                </div>
              )}

              {apiKeys.length === 0 ? (
                <p style={{ fontSize: 12, color: 'var(--text-muted)', margin: 0 }}>No API keys created yet.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {apiKeys.map((k) => (
                    <div key={k.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 12px', borderRadius: 'var(--radius-sm)', background: 'var(--glass-bg)', border: '1px solid var(--glass-border)' }}>
                      <div>
                        <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>{k.name}</div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'monospace' }}>
                          {k.id.slice(0, 8)} • {new Date(k.created_at).toLocaleDateString()}
                        </div>
                      </div>
                      <button onClick={() => handleRevokeKey(k.id)} className="icon-btn" style={{ color: '#fb7185' }} title="Revoke key">
                        <Trash2 style={{ width: 14, height: 14 }} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Right column: Organizations & Members */}
          <div style={{ gridColumn: 'span 7', display: 'flex', flexDirection: 'column', gap: 20 }}>
            <div className="glass-card" style={{ padding: 20 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
                <Building2 style={{ width: 16, height: 16, color: '#34d399' }} />
                <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>Organizations</h2>
              </div>

              <form onSubmit={handleCreateOrg} style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
                <input
                  type="text"
                  className="glass-input"
                  style={{ flex: 1, padding: '8px 12px', fontSize: 13 }}
                  placeholder="New organization name..."
                  maxLength={255} aria-label="New organization name" value={newOrgName}
                  onChange={(e) => setNewOrgName(e.target.value)}
                />
                <button type="submit" className="btn-primary" style={{ fontSize: 12, padding: '8px 14px' }}>
                  <Plus style={{ width: 14, height: 14 }} />
                  Create
                </button>
              </form>

              {orgs.length === 0 ? (
                <p style={{ fontSize: 12, color: 'var(--text-muted)', margin: 0 }}>
                  You do not belong to any organization yet. Create one above to manage team members.
                </p>
              ) : (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {orgs.map((org) => (
                    <button
                      key={org.id}
                      onClick={() => setSelectedOrgId(org.id)}
                      className={`filter-tab ${selectedOrgId === org.id ? 'active' : ''}`}
                      style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
                    >
                      <span>{org.name}</span>
                      {org.role && <span className="badge badge-info" style={{ fontSize: 10 }}>{org.role}</span>}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {selectedOrg && (
              <div className="glass-card" style={{ padding: 20 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Users style={{ width: 16, height: 16, color: '#fbbf24' }} />
                    <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
                      Members — {selectedOrg.name}
                    </h2>
                  </div>
                  <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'monospace' }}>/{selectedOrg.slug}</span>
                </div>

                {['owner', 'admin'].includes((selectedOrg.role || '').toLowerCase()) && (
                  <form onSubmit={handleInviteMember} style={{ display: 'flex', gap: 8, marginBottom: 16, flexWrap: 'wrap' }}>
                    <input
                      type="email"
                      required
                      className="glass-input"
                      style={{ flex: 1, minWidth: 180, padding: '8px 12px', fontSize: 13 }}
                      placeholder="Registered user email..."
                      aria-label="Member email" value={inviteEmail}
                      onChange={(e) => setInviteEmail(e.target.value)}
                    />
                    <select
                      className="glass-input"
                      style={{ padding: '8px 12px', fontSize: 13 }}
                      aria-label="Member role" value={inviteRole}
                      onChange={(e) => setInviteRole(e.target.value)}
                    >
                      <option value="viewer">viewer</option>
                      <option value="member">member</option>
                      <option value="admin">admin</option>
                    </select>
                    <button type="submit" className="neo-btn" style={{ color: '#38bdf8', fontSize: 12 }}>
                      Add Member
                    </button>
                  </form>
                )}

                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {members.map((m) => (
                    <div key={m.user_id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 12px', borderRadius: 'var(--radius-sm)', background: 'var(--glass-bg)', border: '1px solid var(--glass-border)' }}>
                      <div>
                        <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                          {m.full_name || m.email}
                        </div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{m.email}</div>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span className="badge badge-info" style={{ fontSize: 10 }}>{m.role}</span>
                        {['owner', 'admin'].includes((selectedOrg.role || '').toLowerCase()) && user && m.user_id !== user.id && (m.role !== 'owner' || selectedOrg.role === 'owner') && (
                          <button onClick={() => window.confirm(`Remove ${m.email} from ${selectedOrg.name}?`) && handleRemoveMember(m.user_id)} className="icon-btn" style={{ color: '#fb7185' }} title="Remove member">
                            <Trash2 style={{ width: 14, height: 14 }} />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selectedOrg && (
              <div className="glass-card" style={{ padding: 20 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <FolderKanban style={{ width: 16, height: 16, color: '#38bdf8' }} />
                    <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
                      Projects — {selectedOrg.name}
                    </h2>
                  </div>
                  <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{projects.length} project(s)</span>
                </div>

                {['owner', 'admin', 'member'].includes((selectedOrg.role || '').toLowerCase()) && (
                  <form onSubmit={handleCreateProject} style={{ display: 'flex', gap: 8, marginBottom: 14 }}>
                    <input
                      type="text"
                      className="glass-input"
                      style={{ flex: 1, padding: '8px 12px', fontSize: 13 }}
                      placeholder="New project name..."
                      maxLength={255} aria-label="New project name" value={newProjectName}
                      onChange={(e) => setNewProjectName(e.target.value)}
                    />
                    <button type="submit" className="neo-btn" style={{ color: '#38bdf8', fontSize: 12 }}>
                      <Plus style={{ width: 13, height: 13 }} />
                      Create Project
                    </button>
                  </form>
                )}

                {projects.length === 0 ? (
                  <p style={{ fontSize: 12, color: 'var(--text-muted)', margin: 0 }}>
                    No projects yet. Create one to scope repositories and access control to this organization.
                  </p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {projects.map((p) => (
                      <div key={p.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 12px', borderRadius: 'var(--radius-sm)', background: 'var(--glass-bg)', border: '1px solid var(--glass-border)' }}>
                        <div>
                          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>{p.name}</div>
                          {p.description && <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{p.description}</div>}
                        </div>
                        {['owner', 'admin'].includes((selectedOrg.role || '').toLowerCase()) && (
                          <button onClick={() => window.confirm(`Permanently delete project "${p.name}" and all its repositories and history?`) && handleDeleteProject(p.id)} className="icon-btn" style={{ color: '#fb7185' }} title="Delete project">
                            <Trash2 style={{ width: 14, height: 14 }} />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default SettingsView;
