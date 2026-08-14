import React, { useEffect, useRef } from 'react';

export type PipelineStatus = 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED';

export interface PipelineStage {
  id: string;
  name: string;
  status: PipelineStatus;
  progress?: number; // 0-100
  detail?: string;
}

interface PipelineProgressProps {
  stages: PipelineStage[];
  logs: string[];
}

export const PipelineProgress: React.FC<PipelineProgressProps> = ({ stages, logs }) => {
  const logContainerRef = useRef<HTMLDivElement>(null);

  // Auto-scroll logs
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTo({
        top: logContainerRef.current.scrollHeight,
        behavior: 'smooth'
      });
    }
  }, [logs]);

  const totalStages = stages.length;
  const completedStages = stages.filter(s => s.status === 'COMPLETED').length;
  const activeIndex = stages.findIndex(s => s.status === 'RUNNING');
  const activeStage = activeIndex !== -1 ? stages[activeIndex] : null;
  const hasFailed = stages.some(s => s.status === 'FAILED');
  
  // Calculate overall progress: Completed stages (each worth 100/total) + active stage progress
  const overallProgress = totalStages === 0 ? 0 : 
    ((completedStages * 100) + (activeStage?.progress || 0)) / totalStages;

  const getStatusIcon = (status: PipelineStatus) => {
    switch (status) {
      case 'COMPLETED':
        return <svg className="w-5 h-5 text-green-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>;
      case 'FAILED':
        return <svg className="w-5 h-5 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" /></svg>;
      case 'RUNNING':
        return <svg className="w-5 h-5 text-blue-500 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg>;
      default:
        return <div className="w-5 h-5 rounded-full border-2 border-gray-300 dark:border-gray-600"></div>;
    }
  };

  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg shadow-sm border border-gray-200 dark:border-gray-700 overflow-hidden">
      
      {/* Header & Overall Progress */}
      <div className="p-5 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/50">
        <div className="flex justify-between items-center mb-2">
          <h3 className="text-lg font-bold text-gray-900 dark:text-white flex items-center">
            <svg className="w-5 h-5 mr-2 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z" /></svg>
            Ingestion Pipeline
          </h3>
          <span className="text-sm font-medium text-gray-600 dark:text-gray-400">
            {activeStage ? `Stage ${activeIndex + 1}/${totalStages}: ${activeStage.name}` : (hasFailed ? 'Failed' : 'Completed')}
          </span>
        </div>
        
        <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2.5 mb-1 overflow-hidden">
          <div 
            className={`h-2.5 rounded-full transition-all duration-500 ease-in-out
              ${hasFailed ? 'bg-red-600' : 'bg-blue-600'}`}
            style={{ width: `${Math.max(0, Math.min(100, overallProgress))}%` }}
          ></div>
        </div>
        <div className="flex justify-between text-xs text-gray-500 font-mono mt-1">
          <span>0%</span>
          <span>{Math.round(overallProgress)}%</span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-gray-200 dark:divide-gray-700 h-[400px]">
        
        {/* Stages List */}
        <div className="overflow-y-auto p-4 bg-white dark:bg-gray-800">
          <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-4">Pipeline Stages</h4>
          <ul className="space-y-4">
            {stages.map((stage, idx) => (
              <li key={stage.id} className="flex items-start">
                <div className="flex-shrink-0 mt-0.5">
                  {getStatusIcon(stage.status)}
                </div>
                <div className="ml-3 flex-1">
                  <p className={`text-sm font-medium ${
                    stage.status === 'RUNNING' ? 'text-blue-600 dark:text-blue-400' : 
                    stage.status === 'FAILED' ? 'text-red-600 dark:text-red-400' :
                    'text-gray-900 dark:text-gray-100'
                  }`}>
                    {idx + 1}. {stage.name}
                  </p>
                  {stage.detail && (
                    <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">{stage.detail}</p>
                  )}
                  {stage.status === 'RUNNING' && stage.progress !== undefined && (
                    <div className="w-full bg-gray-100 dark:bg-gray-700 rounded-full h-1 mt-2">
                      <div className="bg-blue-500 h-1 rounded-full" style={{ width: `${stage.progress}%` }}></div>
                    </div>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>

        {/* Live Logs */}
        <div className="flex flex-col bg-gray-900">
          <div className="p-3 bg-gray-800 border-b border-gray-700 flex justify-between items-center">
            <h4 className="text-xs font-semibold text-gray-400 uppercase tracking-wider flex items-center">
              <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>
              Execution Logs
            </h4>
            {activeStage && <span className="flex h-2 w-2 relative">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500"></span>
            </span>}
          </div>
          <div ref={logContainerRef} className="flex-1 overflow-y-auto p-4 font-mono text-xs text-gray-300 space-y-1">
            {logs.length === 0 ? (
              <p className="text-gray-600 italic">Waiting for pipeline to start...</p>
            ) : (
              logs.map((log, i) => (
                <div key={i} className="break-all whitespace-pre-wrap">
                  {log.includes('ERROR') || log.includes('Failed') ? (
                    <span className="text-red-400">{log}</span>
                  ) : log.includes('WARN') ? (
                    <span className="text-yellow-400">{log}</span>
                  ) : log.includes('SUCCESS') || log.includes('Completed') ? (
                    <span className="text-green-400">{log}</span>
                  ) : (
                    <span>{log}</span>
                  )}
                </div>
              ))
            )}
          </div>
        </div>

      </div>
    </div>
  );
};
