import React, { useState, useEffect, useRef } from 'react';
import { Target, Search, Sliders, Play } from 'lucide-react';
import useAppStore from '../../store/useAppStore';
import { apiFetch } from '../../api/client';

interface ImpactAnalyzerProps {
  sampleTargets?: string[];
  onAnalyze?: (target: string, depth: number) => void;
  isAnalyzing?: boolean;
}

export const ImpactAnalyzer: React.FC<ImpactAnalyzerProps> = ({ sampleTargets = [], onAnalyze = () => {}, isAnalyzing = false }) => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const selectedImpactTarget = useAppStore((state) => state.selectedImpactTarget);
  const setSelectedImpactTarget = useAppStore((state) => state.setSelectedImpactTarget);

  const [target, setTarget] = useState(selectedImpactTarget || '');
  const [depth, setDepth] = useState(3);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (selectedImpactTarget !== undefined) {
      setTarget(selectedImpactTarget);
    }
  }, [selectedImpactTarget]);

  // Fetch symbol suggestions when typing
  useEffect(() => {
    let current = true;
    setSuggestions([]);
    if (target.trim().length >= 2 && target.length <= 255 && activeRepository?.id) {
      const timer = setTimeout(() => {
        apiFetch<any[]>(`/repositories/${activeRepository.id}/symbols?query=${encodeURIComponent(target)}`)
          .then((res) => {
            if (current && Array.isArray(res)) {
              const names = Array.from(new Set(res.map((s) => s.name))).slice(0, 6);
              setSuggestions(names);

            }
          })
          .catch(() => {});
      }, 250);
      return () => { current = false; clearTimeout(timer); };
    } else {
      setSuggestions([]);
      setShowSuggestions(false);
    }
  }, [target, activeRepository?.id]);

  // Close dropdown on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setShowSuggestions(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleAnalyze = (targetToRun?: string) => {
    const query = targetToRun !== undefined ? targetToRun : target;
    if (activeRepository?.id && !isAnalyzing && query.trim()) {
      setSelectedImpactTarget(query);
      onAnalyze(query, depth);
      setShowSuggestions(false);
    }
  };



  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {/* Top Header & Search Deck Row */}
      <div className="responsive-grid-12" style={{ marginBottom: 0, gap: 16, alignItems: 'center' }}>
        {/* Title Badge & Search Input (8 cols) */}
        <div style={{ gridColumn: 'span 8', position: 'relative' }} ref={dropdownRef}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
            <div className="pure-glass-icon-orb">
              <Target style={{ width: 16, height: 16, color: 'rgba(255, 255, 255, 0.9)' }} />
            </div>
            <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0, letterSpacing: '-0.01em' }}>
              Impact Target & Scope Configuration
            </h3>
          </div>

          <div style={{ position: 'relative' }}>
            <Search style={{ position: 'absolute', left: 16, top: 14, width: 16, height: 16, color: 'rgba(255, 255, 255, 0.7)' }} />
            <input
              id="target-symbol" maxLength={500} aria-label="Impact target"
              type="text"
              value={target}
              onChange={(e) => { setTarget(e.target.value); setShowSuggestions(true); }}
              onFocus={() => suggestions.length > 0 && setShowSuggestions(true)}
              onKeyDown={(e) => e.key === 'Enter' && handleAnalyze()}
              placeholder="Type symbol name or endpoint route (e.g. PaymentService, POST /api/checkout)..."
              style={{
                width: '100%',
                padding: '12px 18px 12px 44px',
                fontSize: 13,
                fontWeight: 500,
                color: 'var(--text-primary)',
                outline: 'none',
                background: 'rgba(255, 255, 255, 0.04)',
                border: '1px solid rgba(255, 255, 255, 0.15)',
                borderTop: '1px solid rgba(255, 255, 255, 0.3)',
                borderRadius: '12px',
                boxShadow: 'inset 0 1px 2px rgba(0, 0, 0, 0.25)'
              }}
            />
          </div>

          {/* Autocomplete Dropdown */}
          {showSuggestions && suggestions.length > 0 && (
            <div
              className="prize-glass-panel"
              style={{
                position: 'absolute',
                top: '100%',
                left: 0,
                right: 0,
                marginTop: 8,
                padding: 8,
                zIndex: 100,
                borderRadius: 14
              }}
            >
              {suggestions.map((sug) => (
                <button
                  key={sug}
                  onClick={() => {
                    setTarget(sug);
                    handleAnalyze(sug);
                  }}
                  style={{
                    width: '100%',
                    textAlign: 'left',
                    padding: '9px 14px',
                    fontSize: 12,
                    color: 'var(--text-primary)',
                    background: 'transparent',
                    border: 'none',
                    borderRadius: 8,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    transition: 'all 0.15s'
                  }}
                  onMouseEnter={(e) => (e.currentTarget.style.background = 'rgba(255, 255, 255, 0.08)')}
                  onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
                >
                  <span style={{ fontWeight: 500 }}>{sug}</span>
                  <span style={{ fontSize: 10, color: 'rgba(255, 255, 255, 0.8)', fontWeight: 700 }}>Select</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Action Button (4 cols) */}
        <div style={{ gridColumn: 'span 4', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', height: '100%' }}>
          <button
            onClick={() => handleAnalyze()}
            disabled={!activeRepository?.id || !target.trim() || isAnalyzing}
            className="prize-btn"
            style={{
              width: '100%',
              height: 46,
              justifyContent: 'center',
              padding: '0 20px',
              fontSize: 13,
              fontWeight: 700,
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              opacity: (!target.trim() || isAnalyzing) ? 0.6 : 1,
              marginTop: 'auto'
            }}
          >
            {isAnalyzing ? (
              <>
                <div className="animate-spin" style={{ width: 16, height: 16, border: '2px solid white', borderTopColor: 'transparent', borderRadius: '50%' }} />
                Analyzing Blast Radius...
              </>
            ) : (
              <>
                <Play style={{ width: 15, height: 15, fill: 'currentColor' }} />
                Calculate Blast Radius
              </>
            )}
          </button>
        </div>
      </div>

      {/* Scope Controls Row: Quick Launch Target Chips & Propagation Depth Slider */}
      <div className="responsive-grid-12" style={{ marginBottom: 0, gap: 16, alignItems: 'center', paddingTop: 2 }}>
        {/* Quick Launch Targets (7 cols) */}
        <div style={{ gridColumn: 'span 7', display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--text-muted)', letterSpacing: '0.04em', textTransform: 'uppercase', whiteSpace: 'nowrap' }}>
            {sampleTargets.length ? 'Repository symbols' : 'Search for a symbol or endpoint'}
          </span>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {sampleTargets.map((st) => (
              <button
                key={st} disabled={isAnalyzing}
                onClick={() => {
                  setTarget(st);
                  handleAnalyze(st);
                }}
                style={{
                  maxWidth: '100%', overflowWrap: 'anywhere', padding: '6px 12px',
                  borderRadius: 10,
                  fontSize: 11,
                  fontWeight: 600,
                  color: target === st ? '#ffffff' : 'var(--text-secondary)',
                  background: target === st ? 'rgba(255, 255, 255, 0.14)' : 'rgba(255, 255, 255, 0.04)',
                  border: target === st ? '1px solid rgba(255, 255, 255, 0.3)' : '1px solid rgba(255, 255, 255, 0.1)',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease'
                }}
              >
                {st}
              </button>
            ))}
          </div>
        </div>

        {/* Propagation Depth Control (5 cols) */}
        <div style={{ 
          gridColumn: 'span 5', 
          display: 'flex', 
          alignItems: 'center', 
          gap: 12,
          padding: '8px 14px',
          background: 'rgba(255, 255, 255, 0.03)',
          border: '1px solid rgba(255, 255, 255, 0.1)',
          borderRadius: 12
        }}>
          <Sliders style={{ width: 15, height: 15, color: 'rgba(255, 255, 255, 0.8)', flexShrink: 0 }} />
          <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
            Depth:
          </span>
          <input
            id="depth-slider"
            type="range"
            min="1"
            max="6" aria-label="Propagation depth"
            value={depth}
            onChange={(e) => setDepth(parseInt(e.target.value))}
            style={{ flex: 1, minWidth: 0, accentColor: 'rgba(255, 255, 255, 0.8)', cursor: 'pointer' }}
          />
          <span className="prize-badge" style={{ minWidth: 62, textAlign: 'center', justifyContent: 'center' }}>
            {depth} {depth === 1 ? 'Hop' : 'Hops'}
          </span>
        </div>
      </div>
    </div>
  );
};

export default ImpactAnalyzer;

