import React from 'react';
import { Network, AlertTriangle, Sparkles, Database, FolderGit2, Activity, Settings, GitCommit } from 'lucide-react';
import useAppStore from '../../store/useAppStore';

export const Sidebar: React.FC = () => {
  const activeTab = useAppStore((state) => state.activeTab);
  const setActiveTab = useAppStore((state) => state.setActiveTab);
  const riskCount = useAppStore((state) => state.riskCount);
  const isMobileSidebarOpen = useAppStore((state) => state.isMobileSidebarOpen);
  const isSidebarCollapsed = useAppStore((state) => state.isSidebarCollapsed);

  const navGroups = [
    {
      title: 'Core Engine',
      items: [
        { id: 'repositories', label: 'Repositories', icon: FolderGit2 },
        { id: 'graph-explorer', label: 'Architecture Graph', icon: Network },
      ]
    },
    {
      title: 'Analysis & Risk',
      items: [
        { id: 'impact-analysis', label: 'Impact Analysis', icon: Activity },
        { id: 'risk-analysis', label: 'Risk Hotspots', icon: AlertTriangle, badge: riskCount > 0 ? String(riskCount) : undefined },
      ]
    },
    {
      title: 'Intelligence Matrix',
      items: [
        { id: 'ai-assistant', label: 'AI Assistant', icon: Sparkles },
        { id: 'api-matrix', label: 'API & Data Matrix', icon: Database },
        { id: 'code-intel', label: 'Symbols & History', icon: GitCommit },
      ]
    },
    {
      title: 'Workspace',
      items: [
        { id: 'settings', label: 'Account & Settings', icon: Settings },
      ]
    }
  ];

  return (
    <aside className={`glass-sidebar ${isMobileSidebarOpen ? 'open' : ''} ${isSidebarCollapsed && !isMobileSidebarOpen ? 'collapsed' : ''}`}>
      {navGroups.map((group) => (
        <div key={group.title} className="sidebar-group">
          <div className="sidebar-group-title">{group.title}</div>
          <nav style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            {group.items.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  className={`nav-item ${isActive ? 'active' : ''}`}
                  onClick={() => setActiveTab(item.id)}
                  aria-current={isActive ? 'page' : undefined}
                  title={isSidebarCollapsed ? item.label : undefined}
                >
                  <Icon className="nav-icon" />
                  <span>{item.label}</span>
                  {item.badge && <span className="nav-badge">{item.badge}</span>}
                </button>
              );
            })}
          </nav>
        </div>
      ))}
    </aside>
  );
};

export default Sidebar;

