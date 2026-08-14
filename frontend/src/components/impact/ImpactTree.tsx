import React, { useState } from 'react';
import { Zap, Server, Database, FileText, ChevronRight, ChevronDown, Search, AlertCircle, Info, Sparkles } from 'lucide-react';

export interface ImpactNode {
  id: string;
  name: string;
  type: 'api' | 'service' | 'database' | 'file';
  confidence: 'high' | 'medium' | 'low';
  depth: number;
  filePath?: string;
  qualified_name?: string;
  children?: ImpactNode[];
}

interface ImpactTreeProps {
  data?: ImpactNode[];
  targetSymbol?: string;
  hasAnalyzed?: boolean;
  isAnalyzing?: boolean;
  onSelectSample?: (sample: string) => void;
}

const NodeIcon = ({ type }: { type: ImpactNode['type'] }) => {
  switch (type) {
    case 'api': return <Zap style={{ width: 14, height: 14, color: '#c084fc' }} />;
    case 'service': return <Server style={{ width: 14, height: 14, color: 'var(--text-secondary)' }} />;
    case 'database': return <Database style={{ width: 14, height: 14, color: '#34d399' }} />;
    case 'file': return <FileText style={{ width: 14, height: 14, color: '#94a3b8' }} />;
    default: return <FileText style={{ width: 14, height: 14, color: '#94a3b8' }} />;
  }
};

const ConfidenceBadge = ({ confidence }: { confidence: ImpactNode['confidence'] }) => {
  const badgeStyle = confidence === 'high'
    ? { background: 'rgba(52, 211, 153, 0.14)', color: '#34d399', border: '1px solid rgba(52, 211, 153, 0.3)' }
    : confidence === 'medium'
    ? { background: 'rgba(251, 191, 36, 0.14)', color: '#fbbf24', border: '1px solid rgba(251, 191, 36, 0.3)' }
    : { background: 'rgba(244, 63, 94, 0.14)', color: '#f43f5e', border: '1px solid rgba(244, 63, 94, 0.3)' };

  return (
    <span style={{ fontSize: 10, fontWeight: 600, padding: '2px 8px', borderRadius: 'var(--radius-full)', ...badgeStyle }}>
      {confidence} confidence
    </span>
  );
};

const TreeNode: React.FC<{ node: ImpactNode; level: number }> = ({ node, level }) => {
  const [isOpen, setIsOpen] = useState(true);
  const hasChildren = node.children && node.children.length > 0;

  return (
    <div style={{ marginLeft: level > 0 ? 16 : 0, marginTop: 4 }}>
      <div 
        onClick={() => hasChildren && setIsOpen(!isOpen)}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          padding: '8px 12px',
          borderRadius: 'var(--radius-md)',
          background: 'var(--glass-bg)',
          border: '1px solid var(--glass-border)',
          cursor: hasChildren ? 'pointer' : 'default',
          transition: 'all 0.15s'
        }}
      >
        <span style={{ width: 16, height: 16, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
          {hasChildren ? (isOpen ? <ChevronDown style={{ width: 14, height: 14 }} /> : <ChevronRight style={{ width: 14, height: 14 }} />) : null}
        </span>
        <NodeIcon type={node.type} />
        
        <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minWidth: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', fontFamily: node.type === 'file' ? 'JetBrains Mono, monospace' : 'inherit' }}>
              {node.name}
            </span>
          </div>
          {node.filePath && (
            <span style={{ fontSize: 10, fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {node.filePath}
            </span>
          )}
        </div>

        <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'JetBrains Mono, monospace' }}>
          hop {node.depth}
        </span>
        <ConfidenceBadge confidence={node.confidence} />
      </div>
      
      {isOpen && hasChildren && (
        <div style={{ borderLeft: '1px solid var(--glass-border)', marginLeft: 12, paddingLeft: 4 }}>
          {node.children!.map((child) => (
            <TreeNode key={child.id} node={child} level={level + 1} />
          ))}
        </div>
      )}
    </div>
  );
};

export const ImpactTree: React.FC<ImpactTreeProps> = ({
  data = [],
  targetSymbol = '',
  hasAnalyzed = false,
  isAnalyzing = false,
  onSelectSample
}) => {
  const [filterQuery, setFilterQuery] = useState('');

  if (isAnalyzing) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: 48, gap: 12 }}>
        <div className="animate-spin" style={{ width: 28, height: 28, border: '3px solid var(--accent)', borderTopColor: 'transparent', borderRadius: '50%' }} />
        <span style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-secondary)' }}>
          Traversing dependency graph for <strong>{targetSymbol}</strong>...
        </span>
      </div>
    );
  }

  if (!hasAnalyzed) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: 40, textAlign: 'center', gap: 12 }}>
        <div style={{ width: 44, height: 44, borderRadius: '50%', background: 'var(--glass-bg)', border: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent)' }}>
          <Sparkles style={{ width: 22, height: 22 }} />
        </div>
        <div>
          <h4 style={{ fontSize: 15, fontWeight: 600, color: 'var(--text-primary)', margin: '0 0 6px 0' }}>
            Impact Dependency Tree
          </h4>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', margin: 0, maxWidth: 420 }}>
            Enter a target symbol or API above and click <strong>Calculate Blast Radius</strong> to trace direct and transitive dependencies.
          </p>
        </div>
      </div>
    );
  }

  if (!data || data.length === 0) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', padding: 24, gap: 16 }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12, padding: 16, background: 'rgba(239, 68, 68, 0.08)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(239, 68, 68, 0.2)' }}>
          <AlertCircle style={{ width: 20, height: 20, color: '#f87171', flexShrink: 0, marginTop: 2 }} />
          <div>
            <h4 style={{ fontSize: 14, fontWeight: 600, color: '#f87171', margin: '0 0 4px 0' }}>
              No Impact Dependencies Found
            </h4>
            <p style={{ fontSize: 12, color: 'var(--text-secondary)', margin: 0, lineHeight: 1.5 }}>
              No matching symbol or downstream calls found for <strong>"{targetSymbol}"</strong> in the repository index.
            </p>
          </div>
        </div>

        <div style={{ padding: 16, background: 'var(--glass-bg)', borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 8 }}>
            <Info style={{ width: 14, height: 14, color: 'var(--accent)' }} />
            <span>Try searching for existing repository symbols or sample targets:</span>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
            {['PaymentService', 'POST /api/checkout', 'AuthService', 'DatabasePool', 'health_check', 'CitationBuilder'].map((st) => (
              <button
                key={st}
                onClick={() => onSelectSample && onSelectSample(st)}
                className="btn-ghost"
                style={{
                  fontSize: 11,
                  padding: '4px 12px',
                  borderRadius: 'var(--radius-full)',
                  background: 'var(--glass-bg-hover)',
                  borderColor: 'var(--glass-border-hover)',
                  color: 'var(--accent-hover)'
                }}
              >
                {st}
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  // Filter nodes if search query typed
  const filteredData = filterQuery.trim()
    ? data.filter(n => n.name.toLowerCase().includes(filterQuery.toLowerCase()) || (n.filePath && n.filePath.toLowerCase().includes(filterQuery.toLowerCase())))
    : data;

  const groupedData: Record<string, ImpactNode[]> = {
    api: filteredData.filter(n => n.type === 'api'),
    service: filteredData.filter(n => n.type === 'service'),
    database: filteredData.filter(n => n.type === 'database'),
    file: filteredData.filter(n => n.type === 'file'),
  };

  const GroupHeader = ({ title, type }: { title: string; type: string }) => {
    const groupNodes = groupedData[type];
    if (!groupNodes || groupNodes.length === 0) return null;
    
    return (
      <div style={{ marginBottom: 16 }}>
        <h4 style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--text-muted)', marginBottom: 8, paddingBottom: 4, borderBottom: '1px solid var(--glass-border)' }}>
          {title} ({groupNodes.length})
        </h4>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          {groupNodes.map(node => <TreeNode key={node.id} node={node} level={0} />)}
        </div>
      </div>
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h3 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            Affected Graph Components
          </h3>
          <span style={{ fontSize: 12, color: 'var(--text-tertiary)' }}>
            Showing {filteredData.length} of {data.length} impacted dependencies for <strong>{targetSymbol}</strong>
          </span>
        </div>

        {/* Filter Input inside Tree */}
        <div style={{ position: 'relative', width: 220 }}>
          <Search style={{ position: 'absolute', left: 10, top: 9, width: 14, height: 14, color: 'var(--text-muted)' }} />
          <input
            type="text"
            placeholder="Filter components..."
            value={filterQuery}
            onChange={(e) => setFilterQuery(e.target.value)}
            className="glass-input"
            style={{ width: '100%', padding: '6px 12px 6px 30px', fontSize: 12, borderRadius: 'var(--radius-md)' }}
          />
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <GroupHeader title="Affected APIs & Endpoints" type="api" />
        <GroupHeader title="Affected Services & Handlers" type="service" />
        <GroupHeader title="Affected Database Entities" type="database" />
        <GroupHeader title="Affected Source Files" type="file" />
      </div>
    </div>
  );
};

export default ImpactTree;
