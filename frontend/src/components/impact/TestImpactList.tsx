import React, { useState } from 'react';
import { TestTube2, Copy, Check } from 'lucide-react';

export interface TestImpact {
  id?: string;
  testPath?: string;
  testFile?: string;
  testName: string;
  confidence?: 'high' | 'medium' | 'low' | any;
  reason?: string;
}

interface TestImpactListProps {
  tests?: TestImpact[];
  hasAnalyzed?: boolean;
}

export const TestImpactList: React.FC<TestImpactListProps> = ({ tests = [], hasAnalyzed = false }) => {
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const handleCopy = (id: string, cmd: string) => {
    navigator.clipboard.writeText(cmd);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  if (!tests || tests.length === 0) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <h3 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <TestTube2 style={{ width: 16, height: 16, color: 'var(--accent)' }} />
            Impacted Test Suite
          </h3>
          <span className="badge badge-secondary" style={{ fontSize: 10 }}>0 tests</span>
        </div>
        <p style={{ fontSize: 12, color: 'var(--text-muted)', margin: 0, padding: '12px 0' }}>
          {hasAnalyzed ? 'No regression tests identified as impacted by this change.' : 'Run an analysis to identify impacted test suites.'}
        </p>
      </div>
    );
  }

  const ConfidenceIcon = ({ confidence }: { confidence?: string }) => {
    const color = confidence === 'high' ? '#34d399' : confidence === 'medium' ? '#fbbf24' : '#fb7185';
    return (
      <span
        style={{
          width: 8,
          height: 8,
          borderRadius: '50%',
          background: color,
          display: 'inline-block',
          boxShadow: `0 0 6px ${color}`,
          flexShrink: 0,
          marginTop: 6
        }}
        title={`${confidence || 'medium'} confidence`}
      />
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <h3 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
          <TestTube2 style={{ width: 16, height: 16, color: 'var(--accent)' }} />
          Impacted Test Suite
        </h3>
        <span className="badge badge-info" style={{ fontSize: 11, fontWeight: 600 }}>
          {tests.length} regression {tests.length === 1 ? 'test' : 'tests'} to run
        </span>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {tests.map((test, idx) => {
          const testId = test.id || `test_${idx}`;
          const path = test.testPath || test.testFile || 'tests/unit/test_impact.py';
          const name = test.testName || 'test_regression';
          const cmd = `pytest ${path} -k "${name.split(' ')[0]}"`;
          const isCopied = copiedId === testId;

          return (
            <div
              key={testId}
              style={{
                padding: '10px 14px',
                borderRadius: 'var(--radius-md)',
                background: 'var(--glass-bg)',
                border: '1px solid var(--glass-border)',
                display: 'flex',
                alignItems: 'flex-start',
                gap: 12,
                transition: 'all 0.15s'
              }}
            >
              <ConfidenceIcon confidence={test.confidence} />

              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 2 }}>
                  <p style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', margin: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {name}
                  </p>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <span className={`badge ${test.reason === 'direct dependency call' || test.reason === 'direct' ? 'badge-info' : 'badge-warning'}`} style={{ fontSize: 10, padding: '2px 6px' }}>
                      {test.reason || 'Impacted'}
                    </span>
                    <button
                      onClick={() => handleCopy(testId, cmd)}
                      className="btn-ghost"
                      style={{
                        padding: '3px 8px',
                        fontSize: 10,
                        gap: 4,
                        borderRadius: 'var(--radius-sm)',
                        background: 'var(--glass-bg-hover)'
                      }}
                      title={`Copy: ${cmd}`}
                    >
                      {isCopied ? <Check style={{ width: 12, height: 12, color: '#34d399' }} /> : <Copy style={{ width: 12, height: 12 }} />}
                      {isCopied ? 'Copied' : 'Copy Run'}
                    </button>
                  </div>
                </div>

                <p style={{ fontSize: 11, fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-tertiary)', margin: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {path}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default TestImpactList;
