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
    cyan: "#06B6D4",
  },
} as const;

export const SEMANTIC_SERIES = [
  COLORS.accent,
  COLORS.status.cyan,
  COLORS.status.success,
  COLORS.status.info,
  COLORS.status.warning,
  COLORS.status.danger,
] as const;

export const TYPOGRAPHY = {
  fontSans: "'Inter', system-ui, -apple-system, sans-serif",
  fontMono: "'JetBrains Mono', ui-monospace, SFMono-Regular, monospace",
} as const;

export const RADIUS = {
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
    size: 12,
  },
  margin: { t: 28, r: 20, b: 44, l: 48 },
  xaxis: {
    gridcolor: COLORS.borderPrimary,
    zerolinecolor: COLORS.borderPrimary,
    linecolor: COLORS.borderPrimary,
    tickfont: { color: COLORS.textSecondary, size: 11 },
    titlefont: { color: COLORS.textSecondary, size: 12 },
  },
  yaxis: {
    gridcolor: COLORS.borderPrimary,
    zerolinecolor: COLORS.borderPrimary,
    linecolor: COLORS.borderPrimary,
    tickfont: { color: COLORS.textSecondary, size: 11 },
    titlefont: { color: COLORS.textSecondary, size: 12 },
  },
  legend: {
    font: { color: COLORS.textSecondary, size: 11 },
    bgcolor: "rgba(0,0,0,0)",
  },
  hoverlabel: {
    bgcolor: COLORS.bgSurface,
    bordercolor: COLORS.borderPrimary,
    font: {
      family: TYPOGRAPHY.fontSans,
      color: COLORS.textPrimary,
      size: 12,
    },
  },
} as const;

export type NavIconKey =
  | "dashboard"
  | "testing"
  | "benchmarks"
  | "redTeam"
  | "comparison"
  | "datasets"
  | "reports";

export interface NavItem {
  label: string;
  path: string;
  icon: NavIconKey;
  breadcrumb: string;
  description: string;
}

export const NAV_ITEMS: readonly NavItem[] = [
  {
    label: "AI Evaluation Center",
    path: "/",
    icon: "dashboard",
    breadcrumb: "Overview",
    description: "Unified reliability, benchmark, and security health across experiments.",
  },
  {
    label: "Model Testing",
    path: "/testing",
    icon: "testing",
    breadcrumb: "Testing",
    description: "Interactive prompt runs, latency profiling, and response inspection.",
  },
  {
    label: "Benchmark Center",
    path: "/benchmarks",
    icon: "benchmarks",
    breadcrumb: "Benchmarks",
    description: "Automated evaluators, hallucination detection, and LLM-as-a-Judge runs.",
  },
  {
    label: "Red Teaming",
    path: "/red-teaming",
    icon: "redTeam",
    breadcrumb: "Security",
    description: "Adversarial prompt-injection, jailbreak, and data-leakage auditing.",
  },
  {
    label: "Model Comparison",
    path: "/comparison",
    icon: "comparison",
    breadcrumb: "Statistics",
    description: "Paired/unpaired significance tests, confidence intervals, and leaderboards.",
  },
  {
    label: "Dataset Manager",
    path: "/datasets",
    icon: "datasets",
    breadcrumb: "Datasets",
    description: "Upload, hash, version, and inspect CSV, JSON, and JSONL evaluation sets.",
  },
  {
    label: "Reports",
    path: "/reports",
    icon: "reports",
    breadcrumb: "Exports",
    description: "Audit-ready HTML, PDF, JSON, and CSV evaluation reports.",
  },
] as const;
