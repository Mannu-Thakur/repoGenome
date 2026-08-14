import React, { useState, useEffect, useRef } from 'react';
import { Target, Search, Sliders, Play } from 'lucide-react';
import useAppStore from '../../store/useAppStore';
import { apiFetch } from '../../api/client';

interface ImpactAnalyzerProps {
  onAnalyze?: (target: string, depth: number) => void;
  isAnalyzing?: boolean;
}

export const ImpactAnalyzer: React.FC<ImpactAnalyzerProps> = ({ onAnalyze = () => {}, isAnalyzing = false }) => {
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
    if (target.trim().length >= 2 && activeRepository?.id) {
      const timer = setTimeout(() => {
        apiFetch<any[]>(`/repositories/${activeRepository.id}/symbols?query=${encodeURIComponent(target)}`)
          .then((res) => {
            if (Array.isArray(res)) {
              const names = Array.from(new Set(res.map((s) => s.name))).slice(0, 6);
              setSuggestions(names);
              setShowSuggestions(names.length > 0);
            }
          })
          .catch(() => {});
      }, 250);
      return () => clearTimeout(timer);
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
    if (query.trim()) {
      setSelectedImpactTarget(query);
      onAnalyze(query, depth);
      setShowSuggestions(false);
    }
  };

  const sampleTargets = ['PaymentService', 'POST /api/checkout', 'AuthService', 'DatabasePool', 'health_check'];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Top Header & Search Deck Row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(12, 1fr)', gap: 16, alignItems: 'center' }}>
        {/* Title Badge & Search Input (8 cols) */}
        <div style={{ gridColumn: 'span 8', position: 'relative' }} ref={dropdownRef}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
            <div style={{ width: 28, height: 28, borderRadius: 8, background: 'rgba(14, 165, 233, 0.15)', border: '1px solid rgba(14, 165, 233, 0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Target style={{ width: 15, height: 15, color: 'var(--accent)' }} />
            </div>
            <h3 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', margin: 0, letterSpacing: '-0.01em' }}>
              Impact Target & Scope Configuration
            </h3>
          </div>

          <div style={{ position: 'relative' }}>
            <Search style={{ position: 'absolute', left: 14, top: 12, width: 16, height: 16, color: 'var(--accent)' }} />
            <input
              id="target-symbol"
              type="text"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
              onFocus={() => suggestions.length > 0 && setShowSuggestions(true)}
              onKeyDown={(e) => e.key === 'Enter' && handleAnalyze()}
              placeholder="Type symbol name or endpoint route (e.g. PaymentService, POST /api/checkout)..."
              className="neo-inset"
              style={{
                width: '100%',
                padding: '11px 16px 11px 40px',
                fontSize: 13,
                fontWeight: 500,
                color: 'var(--text-primary)',
                outline: 'none',
                borderRadius: 'var(--radius-md)',
                background: 'rgba(11, 15, 25, 0.7)',
                border: '1px solid var(--glass-border)'
              }}
            />
          </div>

          {/* Autocomplete Dropdown */}
          {showSuggestions && suggestions.length > 0 && (
            <div
              className="neo-card"
              style={{
                position: 'absolute',
                top: '100%',
                left: 0,
                right: 0,
                marginTop: 6,
                padding: 6,
                zIndex: 100,
                background: 'var(--bg-surface-elevated)',
                borderColor: 'var(--glass-border-hover)'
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
                    padding: '8px 12px',
                    fontSize: 12,
                    color: 'var(--text-primary)',
                    background: 'transparent',
                    border: 'none',
                    borderRadius: 6,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between'
                  }}
                  onMouseEnter={(e) => (e.currentTarget.style.background = 'rgba(56, 189, 248, 0.1)')}
                  onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
                >
                  <span style={{ fontWeight: 500 }}>{sug}</span>
                  <span style={{ fontSize: 10, color: 'var(--accent)', fontWeight: 600 }}>Select</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Action Button (4 cols) */}
        <div style={{ gridColumn: 'span 4', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', height: '100%' }}>
          <button
            onClick={() => handleAnalyze()}
            disabled={!target.trim() || isAnalyzing}
            className="neo-btn-primary"
            style={{
              width: '100%',
              height: 44,
              justifyContent: 'center',
              padding: '0 20px',
              fontSize: 13,
              fontWeight: 700,
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              borderRadius: 'var(--radius-md)',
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
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(12, 1fr)', gap: 16, alignItems: 'center', paddingTop: 4 }}>
        {/* Quick Launch Targets (7 cols) */}
        <div style={{ gridColumn: 'span 7', display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--text-muted)', letterSpacing: '0.04em', textTransform: 'uppercase', whiteSpace: 'nowrap' }}>
            Quick Samples:
          </span>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {sampleTargets.map((st) => (
              <button
                key={st}
                onClick={() => {
                  setTarget(st);
                  handleAnalyze(st);
                }}
                className={`neo-btn ${target === st ? 'active' : ''}`}
                style={{
                  fontSize: 11,
                  fontWeight: 500,
                  padding: '4px 12px',
                  borderRadius: 'var(--radius-full)',
                  borderColor: target === st ? 'var(--accent)' : 'rgba(255, 255, 255, 0.08)',
                  background: target === st ? 'var(--accent-subtle)' : 'rgba(255, 255, 255, 0.03)',
                  color: target === st ? '#ffffff' : 'var(--text-secondary)'
                }}
              >
                {st}
              </button>
            ))}
          </div>
        </div>

        {/* Propagation Depth Control (5 cols) */}
        <div style={{ gridColumn: 'span 5', display: 'flex', alignItems: 'center', gap: 12, padding: '8px 14px', background: 'rgba(15, 21, 33, 0.6)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(255, 255, 255, 0.06)' }}>
          <Sliders style={{ width: 14, height: 14, color: 'var(--accent)', flexShrink: 0 }} />
          <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
            Depth:
          </span>
          <input
            id="depth-slider"
            type="range"
            min="1"
            max="10"
            value={depth}
            onChange={(e) => setDepth(parseInt(e.target.value))}
            style={{ flex: 1, accentColor: 'var(--accent)', cursor: 'pointer' }}
          />
          <span style={{ fontSize: 11, fontWeight: 700, padding: '2px 8px', borderRadius: 8, background: 'var(--accent-subtle)', color: 'var(--accent)', minWidth: 54, textAlign: 'center' }}>
            {depth} {depth === 1 ? 'Hop' : 'Hops'}
          </span>
        </div>
      </div>
    </div>
  );
};

export default ImpactAnalyzer;

