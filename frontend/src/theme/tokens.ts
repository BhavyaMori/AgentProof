/**
 * AgentProof Design Tokens — Technical Precision Dark-First Theme.
 * Strictly synchronized with AGENTS.md and src/styles/globals.css.
 */

export const COLORS = {
  bgCanvas: "#0B0F14",
  bgSurface: "#121821",
  bgElevated: "#1A222E",
  borderPrimary: "#243041",
  textPrimary: "#E6EDF3",
  textSecondary: "#8B9BB4",
  accent: "#3B82F6",
  accentHover: "#2563EB",
  status: {
    success: "#10B981",
    warning: "#F59E0B",
    danger: "#EF4444",
    info: "#6366F1",
    secondarySeries: "#06B6D4",
  },
} as const;

export const TYPOGRAPHY = {
  fontSans: "'Inter', system-ui, -apple-system, sans-serif",
  fontMono: "'JetBrains Mono', ui-monospace, SFMono-Regular, monospace",
} as const;

export const RADII = {
  card: "12px",
  control: "8px",
  pill: "9999px",
} as const;

export const LAYOUT = {
  sidebarWidth: "240px",
  headerHeight: "56px",
  maxContentWidth: "1440px",
} as const;

export const PLOTLY_BASE_LAYOUT = {
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(0,0,0,0)",
  font: {
    family: TYPOGRAPHY.fontSans,
    color: COLORS.textSecondary,
  },
  xaxis: {
    gridcolor: COLORS.borderPrimary,
    tickfont: { color: COLORS.textSecondary },
  },
  yaxis: {
    gridcolor: COLORS.borderPrimary,
    tickfont: { color: COLORS.textSecondary },
  },
} as const;
