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

const App: React.FC = () => {
  const activeTab = useAppStore((state) => state.activeTab);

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
      default:
        return <RepositoriesView />;
    }
  };

  return (
    <>
      <MainLayout>
        {renderActiveView()}
      </MainLayout>
      <ConnectRepoModal />
    </>
  );
};

export default App;
