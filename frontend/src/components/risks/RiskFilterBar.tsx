import React, { useState, useRef, useEffect } from 'react';
import { RiskSeverity } from './RiskHotspotCard';
import { ChevronDown, Check, Filter } from 'lucide-react';

type FilterSeverity = RiskSeverity | 'ALL';

interface RiskFilterBarProps {
  selectedSeverity?: FilterSeverity;
  onSeverityChange?: (severity: FilterSeverity) => void;
  selectedType?: string;
  onTypeChange?: (type: string) => void;
  availableTypes?: string[];
}

export const RiskFilterBar: React.FC<RiskFilterBarProps> = ({
  selectedSeverity = 'ALL',
  onSeverityChange = () => {},
  selectedType = 'ALL',
  onTypeChange = () => {},
  availableTypes = ['God Class', 'Circular Dependency', 'Layer Violation', 'High Coupling',
    'High Fan Out', 'High Fan In', 'Dead Module', 'Architecture Hotspot', 'Low Test Coverage',
    'Unstable Module', 'Bus Factor Risk', 'Excessive Complexity', 'Orphaned File', 'Duplicate Dependency']
}) => {
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const typeOptions = [
    { value: 'ALL', label: 'All Types' },
    ...availableTypes.map(t => ({ value: t, label: t }))
  ];

  const selectedTypeLabel = typeOptions.find(o => o.value === selectedType)?.label || selectedType;

  const severities: { value: FilterSeverity; label: string; activeStyle: React.CSSProperties }[] = [
    { value: 'ALL', label: 'All', activeStyle: { background: 'rgba(255, 255, 255, 0.12)', color: 'var(--text-primary)', border: 'none' } },
    { value: 'CRITICAL', label: 'Critical', activeStyle: { background: 'rgba(244, 63, 94, 0.2)', color: '#fb7185', border: 'none' } },
    { value: 'HIGH', label: 'High', activeStyle: { background: 'rgba(245, 158, 11, 0.2)', color: '#fbbf24', border: 'none' } },
    { value: 'MEDIUM', label: 'Medium', activeStyle: { background: 'rgba(56, 189, 248, 0.2)', color: '#38bdf8', border: 'none' } },
    { value: 'LOW', label: 'Low', activeStyle: { background: 'rgba(16, 185, 129, 0.2)', color: '#34d399', border: 'none' } },
  ];

  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
      
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        {severities.map((sev) => {
          const isSelected = selectedSeverity === sev.value;
          return (
            <button
              key={sev.value}
              onClick={() => onSeverityChange(sev.value)}
              style={{
                padding: '6px 14px',
                borderRadius: 9999,
                fontSize: 12,
                fontWeight: 600,
                cursor: 'pointer',
                transition: 'all 0.2s',
                border: 'none',
                background: 'rgba(255, 255, 255, 0.05)',
                color: 'var(--text-tertiary)',
                boxShadow: '0 2px 8px rgba(0, 0, 0, 0.2)',
                ...(isSelected ? sev.activeStyle : {})
              }}
              onMouseEnter={(e) => {
                if (!isSelected) e.currentTarget.style.background = 'rgba(255, 255, 255, 0.08)';
              }}
              onMouseLeave={(e) => {
                if (!isSelected) e.currentTarget.style.background = 'rgba(255, 255, 255, 0.05)';
              }}
            >
              {sev.label}
            </button>
          );
        })}
      </div>

      {/* Custom Sleek Dropdown */}
      <div ref={dropdownRef} style={{ position: 'relative', display: 'flex', alignItems: 'center', gap: 8, zIndex: 500 }}>
        <span style={{ fontSize: 12, fontWeight: 500, color: 'var(--text-tertiary)' }}>
          Finding Type:
        </span>
        <button
          type="button"
          aria-expanded={dropdownOpen}
          onClick={() => setDropdownOpen(!dropdownOpen)}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            padding: '7px 16px',
            background: 'rgba(255, 255, 255, 0.06)',
            border: 'none',
            borderRadius: 9999,
            color: 'var(--text-primary)',
            fontSize: 12,
            fontWeight: 500,
            cursor: 'pointer',
            minWidth: 175,
            justifyContent: 'space-between',
            transition: 'all 0.2s',
            boxShadow: '0 4px 14px rgba(0, 0, 0, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.12)'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Filter style={{ width: 13, height: 13, color: '#38bdf8' }} />
            <span>{selectedTypeLabel}</span>
          </div>
          <ChevronDown
            style={{
              width: 14,
              height: 14,
              color: 'var(--text-tertiary)',
              transition: 'transform 0.2s',
              transform: dropdownOpen ? 'rotate(180deg)' : 'rotate(0deg)'
            }}
          />
        </button>

        {dropdownOpen && (
          <div
            style={{
              position: 'absolute',
              top: 'calc(100% + 8px)',
              right: 0,
              minWidth: 210, maxHeight: 'min(320px, 50dvh)', overflowY: 'auto',
              background: '#0f172a',
              border: '1px solid rgba(255, 255, 255, 0.12)',
              borderRadius: 16,
              boxShadow: '0 25px 60px rgba(0, 0, 0, 0.85), 0 0 25px rgba(56, 189, 248, 0.2), inset 0 1px 0 rgba(255, 255, 255, 0.2)',
              padding: '6px',
              zIndex: 1000
            }}
            className="animate-fade-in"
          >
            {typeOptions.map((opt) => {
              const isSelected = selectedType === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => {
                    onTypeChange(opt.value);
                    setDropdownOpen(false);
                  }}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    width: '100%',
                    padding: '8px 12px',
                    borderRadius: 10,
                    fontSize: 12,
                    fontWeight: 500,
                    color: isSelected ? '#38bdf8' : 'var(--text-secondary)',
                    background: isSelected ? 'rgba(56, 189, 248, 0.15)' : 'transparent',
                    border: 'none',
                    cursor: 'pointer',
                    transition: 'all 0.15s',
                    textAlign: 'left'
                  }}
                  onMouseEnter={(e) => {
                    if (!isSelected) {
                      e.currentTarget.style.background = 'rgba(255, 255, 255, 0.08)';
                      e.currentTarget.style.color = 'var(--text-primary)';
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (!isSelected) {
                      e.currentTarget.style.background = 'transparent';
                      e.currentTarget.style.color = 'var(--text-secondary)';
                    }
                  }}
                >
                  <span>{opt.label}</span>
                  {isSelected && <Check style={{ width: 14, height: 14, color: '#38bdf8' }} />}
                </button>
              );
            })}
          </div>
        )}
      </div>

    </div>
  );
};

export default RiskFilterBar;


