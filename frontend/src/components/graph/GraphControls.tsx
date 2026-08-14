import React, { useState, useRef, useEffect } from 'react';
import { ZoomIn, ZoomOut, Target, Expand, Shrink, Filter, Search, RefreshCw, ChevronDown, Check, LayoutGrid } from 'lucide-react';

interface GraphControlsProps {
  onZoomIn?: () => void;
  onZoomOut?: () => void;
  onFit?: () => void;
  onMaximizeToggle?: () => void;
  isFullScreen?: boolean;
  layout?: string;
  onLayoutChange?: (layout: string) => void;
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
  onSearch = () => {},
  onFilterTypeChange = () => {},
  selectedFilterType = 'ALL',
  onReset = () => {}
}) => {
  const [showFilterDropdown, setShowFilterDropdown] = useState(false);
  const [showLayoutDropdown, setShowLayoutDropdown] = useState(false);

  const filterDropdownRef = useRef<HTMLDivElement>(null);
  const layoutDropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (filterDropdownRef.current && !filterDropdownRef.current.contains(event.target as Node)) {
        setShowFilterDropdown(false);
      }
      if (layoutDropdownRef.current && !layoutDropdownRef.current.contains(event.target as Node)) {
        setShowLayoutDropdown(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const filterOptions = [
    { id: 'ALL', label: 'All Node Types' },
    { id: 'file', label: 'Files / Modules' },
    { id: 'function', label: 'Functions / Methods' },
    { id: 'api', label: 'API Endpoints' },
    { id: 'database', label: 'Database Tables' }
  ];

  const layoutOptions = [
    { id: 'cose', label: 'COSE-Bilkent' },
    { id: 'dagre', label: 'Dagre (Hierarchical)' },
    { id: 'circle', label: 'Circular Layout' },
    { id: 'concentric', label: 'Concentric Rings' },
    { id: 'grid', label: 'Grid Layout' }
  ];

  const currentFilterLabel = filterOptions.find(f => f.id === selectedFilterType)?.label || selectedFilterType;
  const currentLayoutLabel = layoutOptions.find(l => l.id === layout)?.label || layout;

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
          onChange={(e) => onSearch(e.target.value)}
          className="glass-input"
          style={{ width: '100%', paddingLeft: 30, paddingRight: 8, paddingTop: 5, paddingBottom: 5, fontSize: 12, height: 30 }}
        />
      </div>

      {/* Control Buttons Cluster */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 2, background: 'var(--glass-bg)', border: '1px solid var(--glass-border)', padding: 2, borderRadius: 'var(--radius-md)' }}>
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
        
        {/* Custom Layout Selector Popover */}
        <div ref={layoutDropdownRef} style={{ position: 'relative' }}>
          <button
            onClick={() => setShowLayoutDropdown(!showLayoutDropdown)}
            className="icon-btn"
            style={{ padding: '5px 10px', display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 500 }}
            title="Select Graph Layout"
            aria-label="Select Graph Layout"
          >
            <LayoutGrid style={{ width: 13, height: 13, color: 'var(--accent-hover)' }} />
            <span>{currentLayoutLabel}</span>
            <ChevronDown style={{ width: 12, height: 12, opacity: 0.7 }} />
          </button>

          {showLayoutDropdown && (
            <div
              style={{
                position: 'absolute',
                left: 0,
                top: 'calc(100% + 8px)',
                width: 195,
                background: 'var(--bg-surface-elevated)',
                backdropFilter: 'blur(28px)',
                WebkitBackdropFilter: 'blur(28px)',
                border: '1px solid var(--glass-border-hover)',
                borderRadius: 'var(--radius-md)',
                boxShadow: 'var(--glass-shadow-lg)',
                padding: '6px',
                zIndex: 250
              }}
              className="animate-fade-in"
            >
              {layoutOptions.map((opt) => (
                <button
                  key={opt.id}
                  onClick={() => {
                    onLayoutChange(opt.id);
                    setShowLayoutDropdown(false);
                  }}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    width: '100%',
                    padding: '8px 10px',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: 12,
                    fontWeight: 500,
                    color: layout === opt.id ? 'var(--accent-hover)' : 'var(--text-secondary)',
                    background: layout === opt.id ? 'var(--accent-subtle)' : 'transparent',
                    border: 'none',
                    cursor: 'pointer'
                  }}
                >
                  <span>{opt.label}</span>
                  {layout === opt.id && <Check style={{ width: 13, height: 13, color: 'var(--accent-hover)' }} />}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Node Type Filter Popover Menu */}
        <div ref={filterDropdownRef} style={{ position: 'relative' }}>
          <button 
            onClick={() => setShowFilterDropdown(!showFilterDropdown)}
            className={`icon-btn ${selectedFilterType !== 'ALL' ? 'active' : ''}`} 
            style={{ padding: '5px 10px', marginLeft: 4, display: 'flex', alignItems: 'center', gap: 6, fontSize: 12 }} 
            title="Filter by Node Type"
            aria-label="Filter by Node Type"
          >
            <Filter style={{ width: 13, height: 13, color: selectedFilterType !== 'ALL' ? 'var(--accent)' : 'inherit' }} />
            <span>{selectedFilterType === 'ALL' ? 'Filter' : currentFilterLabel}</span>
            <ChevronDown style={{ width: 12, height: 12, opacity: 0.7 }} />
          </button>

          {showFilterDropdown && (
            <div 
              style={{
                position: 'absolute',
                right: 0,
                top: 'calc(100% + 8px)',
                width: 190,
                background: 'var(--bg-surface-elevated)',
                backdropFilter: 'blur(28px)',
                WebkitBackdropFilter: 'blur(28px)',
                border: '1px solid var(--glass-border-hover)',
                borderRadius: 'var(--radius-md)',
                boxShadow: 'var(--glass-shadow-lg)',
                padding: '6px',
                zIndex: 250
              }}
              className="animate-fade-in"
            >
              {filterOptions.map((opt) => (
                <button
                  key={opt.id}
                  className={`dropdown-item ${selectedFilterType === opt.id ? 'selected' : ''}`}
                  onClick={() => {
                    onFilterTypeChange(opt.id);
                    setShowFilterDropdown(false);
                  }}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    width: '100%',
                    padding: '8px 10px',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: 12,
                    fontWeight: 500,
                    color: selectedFilterType === opt.id ? 'var(--accent-hover)' : 'var(--text-secondary)',
                    background: selectedFilterType === opt.id ? 'var(--accent-subtle)' : 'transparent',
                    border: 'none',
                    cursor: 'pointer'
                  }}
                >
                  <span>{opt.label}</span>
                  {selectedFilterType === opt.id && <Check style={{ width: 13, height: 13, color: 'var(--accent-hover)' }} />}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default GraphControls;


