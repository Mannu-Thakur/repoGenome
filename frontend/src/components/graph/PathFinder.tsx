import React, { useState } from 'react';
import { Route, ArrowUpDown, Search, RotateCcw } from 'lucide-react';

interface PathFinderProps {
  onFindPath?: (source: string, target: string) => void;
  availableNodes?: { id: string; name: string }[];
}

export const PathFinder: React.FC<PathFinderProps> = ({ onFindPath = () => {}, availableNodes = [] }) => {
  const [source, setSource] = useState('');
  const [target, setTarget] = useState('');

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (source && target) {
      onFindPath(source, target);
    }
  };

  const handleSwap = () => {
    const temp = source;
    setSource(target);
    setTarget(temp);
  };

  const handleClear = () => {
    setSource('');
    setTarget('');
    onFindPath('', '');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Route style={{ width: 16, height: 16, color: 'var(--accent-hover)' }} />
          <h3 style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Dependency Path Finder</h3>
        </div>
        {(source || target) && (
          <button
            type="button"
            onClick={handleClear}
            className="icon-btn"
            style={{ padding: '3px 6px', fontSize: 11 }}
            title="Reset Path Finder"
          >
            <RotateCcw style={{ width: 12, height: 12 }} />
          </button>
        )}
      </div>
      
      <form onSubmit={handleSearch} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div>
          <label htmlFor="path-source" style={{ display: 'block', fontSize: 11, fontWeight: 500, color: 'var(--text-tertiary)', marginBottom: 4 }}>
            Source Node
          </label>
          <input
            type="text"
            id="path-source"
            value={source}
            onChange={(e) => setSource(e.target.value)}
            placeholder="e.g. AuthService"
            className="glass-input"
            style={{ width: '100%', padding: '6px 12px', fontSize: 12 }}
            list="nodes-list"
          />
        </div>
        
        <div style={{ display: 'flex', justifyContent: 'center', margin: '-4px 0' }}>
          <button
            type="button"
            onClick={handleSwap}
            title="Swap Source & Target"
            aria-label="Swap Source and Target"
            style={{
              width: 26,
              height: 26,
              borderRadius: '50%',
              background: 'var(--glass-bg-hover)',
              border: '1px solid var(--glass-border)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--accent-hover)',
              cursor: 'pointer'
            }}
          >
            <ArrowUpDown style={{ width: 13, height: 13 }} />
          </button>
        </div>

        <div>
          <label htmlFor="path-target" style={{ display: 'block', fontSize: 11, fontWeight: 500, color: 'var(--text-tertiary)', marginBottom: 4 }}>
            Target Node
          </label>
          <input
            type="text"
            id="path-target"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            placeholder="e.g. PostgreSQLPool"
            className="glass-input"
            style={{ width: '100%', padding: '6px 12px', fontSize: 12 }}
            list="nodes-list"
          />
        </div>

        <datalist id="nodes-list">
          {availableNodes.map(n => (
            <option key={n.id} value={n.id} label={n.name} />
          ))}
        </datalist>

        <button
          type="submit"
          disabled={!source || !target}
          className="btn-primary"
          style={{ width: '100%', justifyContent: 'center', padding: '8px 14px', marginTop: 4, fontSize: 12 }}
        >
          <Search style={{ width: 14, height: 14 }} />
          Find Shortest Path
        </button>
      </form>
    </div>
  );
};


export default PathFinder;


