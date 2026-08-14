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
  availableTypes = ['God Class', 'Circular Dependency', 'Layer Violation', 'High Coupling']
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
    { value: 'ALL', label: 'All', activeStyle: { background: 'var(--glass-bg-hover)', color: 'var(--text-primary)', borderColor: 'var(--glass-border-hover)' } },
    { value: 'CRITICAL', label: 'Critical', activeStyle: { background: 'rgba(244, 63, 94, 0.15)', color: '#f43f5e', borderColor: 'rgba(244, 63, 94, 0.3)' } },
    { value: 'HIGH', label: 'High', activeStyle: { background: 'rgba(245, 158, 11, 0.15)', color: '#f59e0b', borderColor: 'rgba(245, 158, 11, 0.3)' } },
    { value: 'MEDIUM', label: 'Medium', activeStyle: { background: 'rgba(59, 130, 246, 0.15)', color: '#60a5fa', borderColor: 'rgba(59, 130, 246, 0.3)' } },
    { value: 'LOW', label: 'Low', activeStyle: { background: 'rgba(16, 185, 129, 0.15)', color: '#10b981', borderColor: 'rgba(16, 185, 129, 0.3)' } },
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
                padding: '5px 12px',
                borderRadius: 'var(--radius-full)',
                fontSize: 12,
                fontWeight: 600,
                cursor: 'pointer',
                transition: 'all 0.15s',
                border: '1px solid var(--glass-border)',
                background: 'var(--glass-bg)',
                color: 'var(--text-tertiary)',
                ...(isSelected ? sev.activeStyle : {})
              }}
            >
              {sev.label}
            </button>
          );
        })}
      </div>

      {/* Custom Sleek Dropdown */}
      <div ref={dropdownRef} style={{ position: 'relative', display: 'flex', alignItems: 'center', gap: 8 }}>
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
            padding: '6px 12px',
            background: 'var(--bg-base)',
            border: `1px solid ${dropdownOpen ? 'var(--accent)' : 'var(--glass-border)'}`,
            borderRadius: 'var(--radius-md)',
            color: 'var(--text-primary)',
            fontSize: 12,
            fontWeight: 500,
            cursor: 'pointer',
            minWidth: 165,
            justifyContent: 'space-between',
            transition: 'all 0.15s',
            boxShadow: dropdownOpen ? '0 0 0 2px rgba(59, 130, 246, 0.18)' : 'none'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Filter style={{ width: 12, height: 12, color: 'var(--accent-hover)' }} />
            <span>{selectedTypeLabel}</span>
          </div>
          <ChevronDown
            style={{
              width: 13,
              height: 13,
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
              top: 'calc(100% + 6px)',
              right: 0,
              minWidth: 190,
              background: 'var(--bg-surface-elevated)',
              backdropFilter: 'blur(20px)',
              WebkitBackdropFilter: 'blur(20px)',
              border: '1px solid var(--glass-border-hover)',
              borderRadius: 'var(--radius-md)',
              boxShadow: 'var(--glass-shadow-lg)',
              padding: '4px',
              zIndex: 250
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
                    padding: '7px 10px',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: 12,
                    fontWeight: 500,
                    color: isSelected ? 'var(--accent-hover)' : 'var(--text-secondary)',
                    background: isSelected ? 'var(--accent-subtle)' : 'transparent',
                    border: 'none',
                    cursor: 'pointer',
                    transition: 'all 0.12s',
                    textAlign: 'left'
                  }}
                  onMouseEnter={(e) => {
                    if (!isSelected) {
                      e.currentTarget.style.background = 'var(--glass-bg-hover)';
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
                  {isSelected && <Check style={{ width: 13, height: 13, color: 'var(--accent-hover)' }} />}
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


