import React, { useState, useEffect } from 'react';
import { Link2, UploadCloud, AlertCircle } from 'lucide-react';
import useAppStore from '../../store/useAppStore';
import { createRepository, uploadRepositoryArchive } from '../../api/repos';
import { listOrganizations, listOrgProjects } from '../../api/auth';

interface ConnectRepoModalProps {
  isOpen?: boolean;
  onClose?: () => void;
  onStartIngestion?: (sourceType: 'github' | 'zip', source: string, branch: string) => void;
}

export const ConnectRepoModal: React.FC<ConnectRepoModalProps> = ({ 
  isOpen, 
  onClose, 
  onStartIngestion = () => {} 
}) => {
  const storeIsOpen = useAppStore((state) => state.isConnectModalOpen);
  const setStoreIsOpen = useAppStore((state) => state.setIsConnectModalOpen);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const token = useAppStore((state) => state.token);

  const modalOpen = isOpen !== undefined ? isOpen : storeIsOpen;
  const handleClose = onClose || (() => setStoreIsOpen(false));

  const [sourceType, setSourceType] = useState<'github' | 'zip'>('github');
  const [githubUrl, setGithubUrl] = useState('');
  const [branch, setBranch] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [projectOptions, setProjectOptions] = useState<Array<{ id: string; label: string }>>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const setActiveTab = useAppStore((state) => state.setActiveTab);

  useEffect(() => {
    if (!modalOpen || !token) {
      setProjectOptions([]);
      setSelectedProjectId('');
      return;
    }
    let mounted = true;
    listOrganizations()
      .then(async (orgs) => {
        if (!mounted || !Array.isArray(orgs)) return;
        const writableOrgs = orgs.filter((o) =>
          ['owner', 'admin', 'member'].includes((o.role || '').toLowerCase())
        );
        const groups = await Promise.all(
          writableOrgs.map(async (org) => {
            const projs = await listOrgProjects(org.id).catch(() => []);
            return (Array.isArray(projs) ? projs : []).map((p) => ({
              id: p.id,
              label: `${org.name} / ${p.name}`,
            }));
          })
        );
        if (mounted) setProjectOptions(groups.flat());
      })
      .catch(() => {
        if (mounted) setProjectOptions([]);
      });
    return () => { mounted = false; };
  }, [modalOpen, token]);

  useEffect(() => {
    if (!modalOpen || isSubmitting) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') handleClose();
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [modalOpen, isSubmitting, handleClose]);

  if (!modalOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isSubmitting || (sourceType === 'zip' && !file)) return;
    setErrorMessage(null);
    if (sourceType === 'github') {
      const rawUrl = githubUrl.trim();
      try {
        const url = new URL(rawUrl);
        if (!rawUrl.startsWith('https://') || /[?#]/.test(rawUrl) || /[\\\s]/.test(rawUrl) ||
            !url.hostname || url.username || url.password || url.port !== '' || !url.pathname.replace(/\//g, '')) {
          throw new Error();
        }
      } catch {
        setErrorMessage('Use an HTTPS repository URL without credentials, query or fragment.');
        return;
      }
    }
    setIsSubmitting(true);

    const repoName = sourceType === 'github' 
      ? githubUrl.trim().split(/[?#]/)[0].split('/').filter(Boolean).pop()?.replace(/\.git$/i, '') || 'new-repository'
      : file ? file.name.replace(/\.zip$/i, '') : 'uploaded-repo';

    try {
      const trimmedBranch = branch.trim() || undefined;
      const projectId = selectedProjectId || undefined;
      const newRepo = sourceType === 'zip' && file
        ? await uploadRepositoryArchive(file, repoName, undefined, projectId)
        : await createRepository({
            name: repoName,
            source_type: sourceType === 'github' ? 'github' : 'archive',
            source_url: githubUrl.trim(),
            branch: trimmedBranch,
            ...(projectId ? { project_id: projectId } : {}),
          });
      if (newRepo) {
        setActiveRepository(newRepo);
        setRepositories([newRepo, ...useAppStore.getState().repositories.filter(r => r.id !== newRepo.id)]);
        onStartIngestion(sourceType, sourceType === 'github' ? githubUrl : (file ? file.name : ''), branch);
        setFile(null);
        setGithubUrl('');
        setBranch('');
        handleClose();
        setActiveTab('graph-explorer');
      }
    } catch (err: any) {
      setErrorMessage(err?.message || 'Failed to connect repository. Please ensure backend server is running.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto" aria-labelledby="modal-title" role="dialog" aria-modal="true">
      <div className="flex items-center justify-center min-h-screen p-4 text-center">
        
        {/* Background overlay with backdrop blur */}
        <div 
          className="fixed inset-0 transition-opacity" 
          style={{ background: 'rgba(0, 0, 0, 0.65)', backdropFilter: 'blur(16px)', WebkitBackdropFilter: 'blur(16px)' }}
          aria-hidden="true" 
          onClick={isSubmitting ? undefined : handleClose}
        />

        <div className="glass-panel connect-panel w-full min-w-0 inline-block align-bottom text-left overflow-hidden shadow-2xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg sm:w-full z-10 animate-fade-in" style={{ border: '1px solid var(--glass-border-hover)', background: 'var(--bg-secondary)', boxShadow: 'var(--glass-shadow-lg)' }}>
          {/* Header */}
          <div style={{ padding: '20px 24px', borderBottom: '1px solid var(--glass-border)', background: 'rgba(255, 255, 255, 0.03)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <div style={{
                width: 40,
                height: 40,
                borderRadius: 'var(--radius-md)',
                background: 'linear-gradient(135deg, rgba(56, 189, 248, 0.2) 0%, rgba(168, 85, 247, 0.15) 100%)',
                border: '1px solid rgba(56, 189, 248, 0.35)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#38bdf8',
                boxShadow: '0 0 16px rgba(56, 189, 248, 0.25)'
              }}>
                <Link2 style={{ width: 20, height: 20 }} />
              </div>
              <div>
                <h3 style={{ fontSize: 17, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }} id="modal-title">
                  Connect Repository
                </h3>
                <p style={{ fontSize: 12, color: 'var(--text-tertiary)', marginTop: 2, margin: 0 }}>
                  Import your codebase to build the architectural graph and enable AI analysis.
                </p>
              </div>
            </div>
          </div>

          <form onSubmit={handleSubmit} style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 18 }}>
            
            {/* Source Type Toggle */}
            <div style={{ display: 'flex', background: 'rgba(0, 0, 0, 0.25)', padding: 4, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
              <button
                type="button"
                onClick={() => setSourceType('github')}
                style={{
                  flex: 1,
                  padding: '9px 14px',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: 13,
                  fontWeight: 600,
                  border: sourceType === 'github' ? '1px solid rgba(56, 189, 248, 0.45)' : '1px solid transparent',
                  cursor: 'pointer',
                  transition: 'all var(--t-fast)',
                  background: sourceType === 'github' ? 'linear-gradient(135deg, rgba(56, 189, 248, 0.22) 0%, rgba(99, 102, 241, 0.18) 100%)' : 'transparent',
                  color: sourceType === 'github' ? '#ffffff' : 'var(--text-tertiary)',
                  boxShadow: sourceType === 'github' ? '0 0 14px rgba(56, 189, 248, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.3)' : 'none',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: 8
                }}
              >
                <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 24 24"><path fillRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" clipRule="evenodd" /></svg>
                GitHub URL
              </button>
              <button
                type="button"
                onClick={() => setSourceType('zip')}
                style={{
                  flex: 1,
                  padding: '9px 14px',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: 13,
                  fontWeight: 600,
                  border: sourceType === 'zip' ? '1px solid rgba(56, 189, 248, 0.45)' : '1px solid transparent',
                  cursor: 'pointer',
                  transition: 'all var(--t-fast)',
                  background: sourceType === 'zip' ? 'linear-gradient(135deg, rgba(56, 189, 248, 0.22) 0%, rgba(99, 102, 241, 0.18) 100%)' : 'transparent',
                  color: sourceType === 'zip' ? '#ffffff' : 'var(--text-tertiary)',
                  boxShadow: sourceType === 'zip' ? '0 0 14px rgba(56, 189, 248, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.3)' : 'none',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: 8
                }}
              >
                <UploadCloud style={{ width: 16, height: 16 }} />
                ZIP Archive
              </button>
            </div>

            {/* Inputs based on type */}
            {sourceType === 'github' ? (
              <div>
                <label htmlFor="github-url" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}>Repository URL</label>
                <input
                  type="url" maxLength={1024}
                  id="github-url"
                  required
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  placeholder="https://github.com/organization/repo"
                  className="glass-input"
                  style={{ width: '100%', padding: '10px 14px', fontSize: 13 }}
                />
              </div>
            ) : (
              <div>
                <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}>Upload Archive (.zip)</label>
                <div style={{
                  border: '2px dashed var(--glass-border-hover)',
                  borderRadius: 'var(--radius-md)',
                  padding: 24,
                  textAlign: 'center',
                  background: 'rgba(0, 0, 0, 0.25)',
                  cursor: 'pointer'
                }}>
                  <UploadCloud style={{ width: 36, height: 36, margin: '0 auto 8px', color: 'var(--accent)' }} />
                  <label htmlFor="file-upload" style={{ cursor: 'pointer', color: '#38bdf8', fontWeight: 600, fontSize: 13 }}>
                    <span>Upload a file</span>
                    <input id="file-upload" name="file-upload" type="file" className="sr-only" accept=".zip" onChange={(e) => setFile(e.target.files?.[0] || null)} />
                  </label>
                  <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>ZIP archive up to 500MB</p>
                  {file && <p style={{ fontSize: 12, fontWeight: 600, color: 'var(--emerald)', marginTop: 6 }} className="break-all">{file.name}</p>}
                </div>
              </div>
            )}

            {sourceType === 'github' && <div>
              <label htmlFor="branch-name" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}>Branch (Optional)</label>
              <input
                type="text"
                id="branch-name"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                placeholder="Use repository default" maxLength={255}
                className="glass-input"
                style={{ width: '100%', padding: '10px 14px', fontSize: 13 }}
              />
            </div>}

            {projectOptions.length > 0 && (
              <div>
                <label htmlFor="project-scope" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}>
                  Organization Project
                </label>
                <select
                  id="project-scope"
                  value={selectedProjectId}
                  onChange={(e) => setSelectedProjectId(e.target.value)}
                  className="glass-input"
                  style={{ width: '100%', padding: '10px 14px', fontSize: 13 }}
                >
                  <option value="">Shared (local development only)</option>
                  {projectOptions.map((opt) => (
                    <option key={opt.id} value={opt.id}>{opt.label}</option>
                  ))}
                </select>
              </div>
            )}

            {!selectedProjectId && (
              <p role="note" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                Local repositories without a project are shared with all users of this instance.
                Staging and production require an organization project.
              </p>
            )}

            {errorMessage && (
              <div style={{ padding: '10px 14px', borderRadius: 'var(--radius-md)', background: 'rgba(239, 68, 68, 0.14)', border: '1px solid rgba(239, 68, 68, 0.35)', color: '#f87171', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
                <AlertCircle style={{ width: 16, height: 16, flexShrink: 0 }} />
                <span>{errorMessage}</span>
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', flexWrap: 'wrap', gap: 10, paddingTop: 16, borderTop: '1px solid var(--glass-border)', background: 'transparent' }}>
              <button
                type="button"
                onClick={isSubmitting ? undefined : handleClose}
                disabled={isSubmitting}
                className="btn-ghost"
                style={{ padding: '9px 18px', fontSize: 13 }}
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSubmitting || (sourceType === 'github' ? !githubUrl.trim() : !file)}
                className="btn-primary"
                style={{ opacity: isSubmitting ? 0.7 : 1, padding: '9px 20px', fontSize: 13, fontWeight: 700, display: 'flex', alignItems: 'center', gap: 8 }}
              >
                {isSubmitting ? (
                  <>
                    <span className="pulse-dot" style={{ width: 12, height: 12 }} />
                    <span>Ingesting Codebase...</span>
                  </>
                ) : (
                  <span>Start Ingestion</span>
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default ConnectRepoModal;
