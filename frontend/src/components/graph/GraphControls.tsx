import React from 'react';
import { ZoomIn, ZoomOut, Target, Expand, Shrink, Search, RefreshCw } from 'lucide-react';

interface GraphControlsProps {
  onZoomIn?: () => void;
  onZoomOut?: () => void;
  onFit?: () => void;
  onMaximizeToggle?: () => void;
  isFullScreen?: boolean;
  layout?: string;
  onLayoutChange?: (layout: string) => void;
  search?: string;
  onSearch?: (term: string) => void;
  onFilterTypeChange?: (type: string) => void;
  selectedFilterType?: string;
  onReset?: () => void;
}

export const GraphControls: React.FC<GraphControlsProps> = ({
  onZoomIn = () => {},
  onZoomOut = () => {},
  onFit = () => {},
  onMaximizeToggle = () => {},
  isFullScreen = false,
  layout = 'cose',
  onLayoutChange = () => {},
  search = '',
  onSearch = () => {},
  onFilterTypeChange = () => {},
  selectedFilterType = 'ALL',
  onReset = () => {}
}) => {
  const filterOptions = [
    { id: 'ALL', label: 'All Node Types' },
    { id: 'module', label: 'Modules' },
    { id: 'class', label: 'Classes' },
    { id: 'function', label: 'Functions / Methods' },
    { id: 'api', label: 'API Endpoints' },
    { id: 'database', label: 'Database Tables' }
  ];

  const layoutOptions = [
    { id: 'cose', label: 'CoSE' },
    { id: 'dagre', label: 'Dagre (Hierarchical)' },
    { id: 'circle', label: 'Circular Layout' },
    { id: 'concentric', label: 'Concentric Rings' },
    { id: 'grid', label: 'Grid Layout' }
  ];

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
      {/* Search Filter Input */}
      <div style={{ position: 'relative', width: 190 }}>
        <Search style={{
          position: 'absolute',
          left: 10,
          top: '50%',
          transform: 'translateY(-50%)',
          width: 13,
          height: 13,
          color: 'var(--text-tertiary)'
        }} />
        <input
          type="text"
          placeholder="Filter nodes..."
          aria-label="Filter nodes"
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          className="glass-input"
          style={{ width: '100%', paddingLeft: 30, paddingRight: 8, paddingTop: 5, paddingBottom: 5, fontSize: 12, height: 30 }}
        />
      </div>

      {/* Control Buttons Cluster */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 2, flexWrap: 'wrap', minWidth: 0, background: 'var(--glass-bg)', border: '1px solid var(--glass-border)', padding: 2, borderRadius: 'var(--radius-md)' }}>
        <button 
          onClick={onZoomIn} 
          className="icon-btn" 
          style={{ padding: '5px 7px' }} 
          title="Zoom In (+)"
          aria-label="Zoom In"
        >
          <ZoomIn style={{ width: 13, height: 13 }} />
        </button>
        
        <button 
          onClick={onZoomOut} 
          className="icon-btn" 
          style={{ padding: '5px 7px' }} 
          title="Zoom Out (-)"
          aria-label="Zoom Out"
        >
          <ZoomOut style={{ width: 13, height: 13 }} />
        </button>
        
        <button 
          onClick={onFit} 
          className="icon-btn" 
          style={{ padding: '5px 7px' }} 
          title="Center & Fit View"
          aria-label="Center and Fit View"
        >
          <Target style={{ width: 13, height: 13 }} />
        </button>

        <button 
          onClick={onMaximizeToggle} 
          className={`icon-btn ${isFullScreen ? 'active' : ''}`} 
          style={{ padding: '5px 7px', color: isFullScreen ? 'var(--accent-hover)' : 'inherit' }} 
          title={isFullScreen ? 'Exit Fullscreen' : 'Fullscreen Canvas View'}
          aria-label={isFullScreen ? 'Exit Fullscreen' : 'Fullscreen Canvas View'}
        >
          {isFullScreen ? <Shrink style={{ width: 13, height: 13, color: 'var(--amber)' }} /> : <Expand style={{ width: 13, height: 13, color: 'var(--accent-hover)' }} />}
        </button>

        <button 
          onClick={onReset} 
          className="icon-btn" 
          style={{ padding: '5px 7px' }} 
          title="Reset Layout & View"
          aria-label="Reset Layout"
        >
          <RefreshCw style={{ width: 13, height: 13 }} />
        </button>
        
        <div style={{ width: 1, height: 14, background: 'var(--glass-border)', margin: '0 2px' }} />
        
        <select className="graph-select" aria-label="Select Graph Layout"
          value={layout} onChange={event => onLayoutChange(event.target.value)}>
          {layoutOptions.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}
        </select>
        <select className="graph-select" aria-label="Filter by Node Type"
          value={selectedFilterType} onChange={event => onFilterTypeChange(event.target.value)}>
          {filterOptions.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}
        </select>
      </div>
    </div>
  );
};

export default GraphControls;
