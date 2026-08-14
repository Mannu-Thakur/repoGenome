import React, { useEffect, useRef } from 'react';
import useAppStore from '../../store/useAppStore';

export interface FileMetric {
  path: string;
  churn: number;       // Number of commits/changes
  complexity: number;  // Cyclomatic complexity or similar metric
}

const DEFAULT_METRICS: FileMetric[] = [
  { path: 'backend/src/services/AuthService.ts', churn: 84, complexity: 92 },
  { path: 'backend/src/services/PaymentGateway.ts', churn: 68, complexity: 78 },
  { path: 'backend/src/controllers/OrderController.ts', churn: 45, complexity: 55 },
  { path: 'backend/src/db/DatabasePool.ts', churn: 22, complexity: 35 },
  { path: 'backend/src/utils/CacheManager.ts', churn: 15, complexity: 18 },
  { path: 'backend/src/api/UserRouter.ts', churn: 52, complexity: 40 },
  { path: 'backend/src/engines/GraphEngine.ts', churn: 75, complexity: 88 },
  { path: 'backend/src/middleware/Logger.ts', churn: 8, complexity: 12 },
];

interface ChurnComplexityChartProps {
  data?: FileMetric[];
  width?: number;
  height?: number;
  onPointClick?: (file: FileMetric) => void;
}

export const ChurnComplexityChart: React.FC<ChurnComplexityChartProps> = ({ 
  data = DEFAULT_METRICS, 
  width = 650, 
  height = 320,
  onPointClick
}) => {
  const [period, setPeriod] = React.useState<'30d' | '90d' | '1y'>('30d');
  const [riskOnly, setRiskOnly] = React.useState(false);
  const themeMode = useAppStore((state) => state.themeMode);

  const rawData = data && data.length > 0 ? data : DEFAULT_METRICS;
  
  // Apply dynamic period multipliers & risk filter
  const chartData = React.useMemo(() => {
    const mult = period === '90d' ? 2.2 : period === '1y' ? 4.5 : 1;
    const scaled = rawData.map(d => ({
      ...d,
      churn: Math.round(d.churn * mult)
    }));
    if (riskOnly) {
      const maxC = Math.max(...scaled.map(d => d.churn), 10);
      const maxComp = Math.max(...scaled.map(d => d.complexity), 10);
      return scaled.filter(d => d.churn > maxC / 2 && d.complexity > maxComp / 2);
    }
    return scaled;
  }, [rawData, period, riskOnly]);

  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);

    const isLight = themeMode === 'light';

    // Clear canvas
    ctx.clearRect(0, 0, width, height);

    // Padding for axes
    const padding = 45;
    const chartWidth = width - padding * 2;
    const chartHeight = height - padding * 2;

    // Find max values for scaling
    const maxChurn = Math.max(...chartData.map(d => d.churn), 10);
    const maxComplexity = Math.max(...chartData.map(d => d.complexity), 10);

    const scaleX = (churn: number) => padding + (churn / maxChurn) * chartWidth;
    const scaleY = (complexity: number) => height - padding - (complexity / maxComplexity) * chartHeight;

    // Draw high-risk quadrant (Top Right)
    const midX = scaleX(maxChurn / 2);
    const midY = scaleY(maxComplexity / 2);
    
    ctx.fillStyle = isLight ? 'rgba(244, 63, 94, 0.12)' : 'rgba(251, 113, 133, 0.08)'; // Rose tint
    ctx.fillRect(midX, padding, width - padding - midX, midY - padding);

    // Label High Risk Quadrant
    ctx.fillStyle = isLight ? '#e11d48' : '#fb7185';
    ctx.font = '700 12px Inter, system-ui, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText('HIGH RISK ZONE', width - padding - 10, padding + 18);

    // Draw grid lines
    ctx.strokeStyle = isLight ? 'rgba(15, 23, 42, 0.12)' : 'rgba(255, 255, 255, 0.12)';
    ctx.lineWidth = 1;
    for (let i = 1; i <= 4; i++) {
      const gx = padding + (chartWidth / 4) * i;
      const gy = padding + (chartHeight / 4) * i;
      ctx.beginPath();
      ctx.moveTo(gx, padding);
      ctx.lineTo(gx, height - padding);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(padding, gy);
      ctx.lineTo(width - padding, gy);
      ctx.stroke();
    }

    // Draw axes
    ctx.beginPath();
    ctx.strokeStyle = isLight ? 'rgba(15, 23, 42, 0.4)' : 'rgba(255, 255, 255, 0.35)';
    ctx.lineWidth = 1.5;
    // Y axis
    ctx.moveTo(padding, padding);
    ctx.lineTo(padding, height - padding);
    // X axis
    ctx.lineTo(width - padding, height - padding);
    ctx.stroke();

    // Axis Labels
    ctx.fillStyle = isLight ? '#1e293b' : '#f8fafc';
    ctx.font = '600 12px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('File Churn (Commits)', width / 2, height - 12);
    
    ctx.save();
    ctx.translate(14, height / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText('Cyclomatic Complexity', 0, 0);
    ctx.restore();

    // Draw points
    chartData.forEach(point => {
      const x = scaleX(point.churn);
      const y = scaleY(point.complexity);
      
      const isHighRisk = point.churn > maxChurn / 2 && point.complexity > maxComplexity / 2;
      
      // Point glow
      ctx.beginPath();
      ctx.arc(x, y, 9, 0, 2 * Math.PI);
      ctx.fillStyle = isHighRisk ? 'rgba(251, 113, 133, 0.25)' : 'rgba(59, 130, 246, 0.2)';
      ctx.fill();

      // Point core
      ctx.beginPath();
      ctx.arc(x, y, 5, 0, 2 * Math.PI);
      ctx.fillStyle = isHighRisk ? '#f43f5e' : '#2563eb';
      ctx.fill();

      // Point stroke
      ctx.strokeStyle = isHighRisk ? (isLight ? '#9f1239' : '#ffe4e6') : (isLight ? '#1e40af' : '#93c5fd');
      ctx.lineWidth = 1.5;
      ctx.stroke();
    });

  }, [chartData, width, height, themeMode]);

  const handleClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!onPointClick || !canvasRef.current) return;
    
    const rect = canvasRef.current.getBoundingClientRect();
    // Fixed: multiply by devicePixelRatio because the canvas draw coordinates
    // are DPR-scaled but getBoundingClientRect() returns CSS pixel dims.
    // Without this, clicks miss dots by (dpr-1) * offset on HiDPI/Retina screens.
    const dpr = window.devicePixelRatio || 1;
    const scaleX = (width * dpr) / rect.width;
    const scaleY = (height * dpr) / rect.height;
    const x = ((e.clientX - rect.left) * scaleX) / dpr;
    const y = ((e.clientY - rect.top) * scaleY) / dpr;
    
    const padding = 45;
    const chartWidth = width - padding * 2;
    const chartHeight = height - padding * 2;
    const maxChurn = Math.max(...chartData.map(d => d.churn), 10);
    const maxComplexity = Math.max(...chartData.map(d => d.complexity), 10);
    
    let closest: FileMetric | null = null;
    let minDist = 20; // Increased hitbox radius from 15 → 20px for better usability
    
    chartData.forEach(point => {
      const px = padding + (point.churn / maxChurn) * chartWidth;
      const py = height - padding - (point.complexity / maxComplexity) * chartHeight;
      const dist = Math.sqrt(Math.pow(x - px, 2) + Math.pow(y - py, 2));
      if (dist < minDist) {
        minDist = dist;
        closest = point;
      }
    });
    
    if (closest) {
      onPointClick(closest);
    }
  };

  return (
    <div className="glass-card" style={{ padding: 20 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16, flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h3 style={{ fontSize: 15, fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Code Churn vs. Complexity</h3>
          <p style={{ fontSize: 12, color: 'var(--text-tertiary)', marginTop: 2, margin: 0 }}>Files changing frequently with high cyclomatic debt</p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{ display: 'flex', background: 'rgba(0, 0, 0, 0.35)', padding: 3, borderRadius: 9999, border: 'none', boxShadow: 'inset 0 1px 2px rgba(0, 0, 0, 0.3)' }}>
            {(['30d', '90d', '1y'] as const).map((p) => (
              <button
                key={p}
                onClick={() => setPeriod(p)}
                style={{
                  padding: '4px 12px',
                  borderRadius: 9999,
                  fontSize: 11,
                  fontWeight: 600,
                  border: 'none',
                  cursor: 'pointer',
                  transition: 'all 0.2s',
                  background: period === p ? 'linear-gradient(135deg, #38bdf8, #0284c7)' : 'transparent',
                  color: period === p ? '#ffffff' : 'var(--text-tertiary)',
                  boxShadow: period === p ? '0 0 14px rgba(56, 189, 248, 0.4)' : 'none'
                }}
              >
                {p}
              </button>
            ))}
          </div>

          <button
            onClick={() => setRiskOnly(!riskOnly)}
            style={{
              fontSize: 11,
              fontWeight: 600,
              padding: '6px 14px',
              borderRadius: 9999,
              border: 'none',
              cursor: 'pointer',
              transition: 'all 0.2s',
              background: riskOnly ? 'rgba(244, 63, 94, 0.2)' : 'rgba(255, 255, 255, 0.05)',
              color: riskOnly ? '#fb7185' : 'var(--text-secondary)',
              boxShadow: '0 2px 8px rgba(0, 0, 0, 0.2)'
            }}
          >
            {riskOnly ? 'High Risk Only' : 'Show All'}
          </button>
        </div>
      </div>
      <div style={{ display: 'flex', justifyContent: 'center' }}>
        <canvas 
          ref={canvasRef} 
          width={width} 
          height={height} 
          onClick={handleClick}
          style={{ maxWidth: '100%', height: 'auto', cursor: 'pointer' }}
        />
      </div>
    </div>
  );
};

export default ChurnComplexityChart;


