import React from 'react';
import MainLayout from './components/layout/MainLayout';
import ConnectRepoModal from './components/ingestion/ConnectRepoModal';
import useAppStore from './store/useAppStore';


// Views
import RepositoriesView from './views/RepositoriesView';
import GraphExplorerView from './views/GraphExplorerView';
import ImpactAnalysisView from './views/ImpactAnalysisView';
import RiskAnalysisView from './views/RiskAnalysisView';
import AiAssistantView from './views/AiAssistantView';
import ApiMatrixView from './views/ApiMatrixView';
import CodeIntelView from './views/CodeIntelView';
import SettingsView from './views/SettingsView';

import ErrorBoundary from './components/common/ErrorBoundary';

const App: React.FC = () => {
  const activeTab = useAppStore((state) => state.activeTab);

  const sessionId = useAppStore(state => state.sessionId);
  const repositoryId = useAppStore(state => state.activeRepository?.id);
  const indexedAt = useAppStore(state => state.activeRepository?.stats?.last_indexed_at);
  const scoped = activeTab !== 'repositories' && activeTab !== 'settings';
  const renderActiveView = () => {
    switch (activeTab) {
      case 'repositories':
        return <RepositoriesView />;
      case 'graph-explorer':
        return <GraphExplorerView />;
      case 'impact-analysis':
        return <ImpactAnalysisView />;
      case 'risk-analysis':
        return <RiskAnalysisView />;
      case 'ai-assistant':
        return <AiAssistantView />;
      case 'api-matrix':
        return <ApiMatrixView />;
      case 'code-intel':
        return <CodeIntelView />;
      case 'settings':
        return <SettingsView />;
      default:
        return <RepositoriesView />;
    }
  };

  return (
    <ErrorBoundary>
      <MainLayout key={sessionId}>
        <React.Fragment key={scoped ? repositoryId + ":" + (indexedAt || "") : activeTab}>{renderActiveView()}</React.Fragment>
      </MainLayout>
      <ConnectRepoModal key={sessionId} />
    </ErrorBoundary>
  );
};

export default App;
