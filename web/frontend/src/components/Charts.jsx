import React from "react";

// Shared chart palette (emerald/navy-friendly, prints well). Charts are pure
// SVG/divs so the dashboard needs no heavy charting dependency.
export const PALETTE = [
  "#0e9f6e", "#2563eb", "#f59e0b", "#7c3aed", "#0ea5b7",
  "#e11d48", "#65a30d", "#d97706", "#64748b", "#db2777",
];

/** Donut chart of sector weights (SVG stroke technique) + legend. */
export function DonutChart({ weights, totalLabel }) {
  const entries = Object.entries(weights || {});
  if (!entries.length) return <p className="muted">No sector data yet — import a portfolio.</p>;

  const R = 70;
  const C = 2 * Math.PI * R;
  let accumulated = 0;

  return (
    <div className="chart-flex">
      <svg width="190" height="190" viewBox="0 0 190 190" role="img" aria-label="Sector allocation donut chart">
        {entries.map(([sector, pct], i) => {
          const len = (pct / 100) * C;
          const dashOffset = -accumulated;
          accumulated += len;
          return (
            <circle
              key={sector}
              cx="95" cy="95" r={R}
              fill="none"
              stroke={PALETTE[i % PALETTE.length]}
              strokeWidth="30"
              strokeDasharray={`${Math.max(len - 2, 0.5)} ${C - len + 2}`}
              strokeDashoffset={dashOffset}
              transform="rotate(-90 95 95)"
            />
          );
        })}
        <text x="95" y="92" textAnchor="middle" fontSize="17" fontWeight="800" fill="#0b2239">
          {totalLabel}
        </text>
        <text x="95" y="112" textAnchor="middle" fontSize="11" fill="#64798c">
          invested
        </text>
      </svg>
      <ul className="legend">
        {entries.map(([sector, pct], i) => (
          <li key={sector}>
            <span className="swatch" style={{ background: PALETTE[i % PALETTE.length] }} />
            <span>{sector}</span>
            <span className="pct">{Number(pct).toFixed(1)}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Horizontal proportional bars, one per sector. */
export function BarChart({ weights }) {
  const entries = Object.entries(weights || {});
  if (!entries.length) return <p className="muted">No sector data yet.</p>;
  const max = Math.max(...entries.map(([, pct]) => Number(pct))) || 1;
  return (
    <div>
      {entries.map(([sector, pct], i) => (
        <div className="bar-row" key={sector}>
          <span className="name" title={sector}>{sector}</span>
          <span className="bar-track">
            <span
              className="bar-fill"
              style={{
                display: "block",
                width: `${(Number(pct) / max) * 100}%`,
                background: PALETTE[i % PALETTE.length],
              }}
            />
          </span>
          <span className="val">{Number(pct).toFixed(1)}%</span>
        </div>
      ))}
    </div>
  );
}
