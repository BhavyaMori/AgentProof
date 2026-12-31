import Plot from "react-plotly.js";
import type { Config, Data, Layout } from "plotly.js";
import { COLORS, PLOTLY_BASE_LAYOUT, SEMANTIC_SERIES } from "@/theme/tokens";
import { cn } from "@/utils/cn";

export const SEMANTIC_CHART_COLORS = {
  primary: COLORS.accent,
  secondary: COLORS.status.cyan,
  success: COLORS.status.success,
  warning: COLORS.status.warning,
  danger: COLORS.status.danger,
  info: COLORS.status.info,
  series: SEMANTIC_SERIES,
} as const;

export interface PlotlyChartProps {
  data: Data[];
  layout?: Partial<Layout>;
  config?: Partial<Config>;
  height?: number;
  className?: string;
}

/**
 * Shared Plotly wrapper applying AgentProof's transparent dark precision theme.
 */
export function PlotlyChart({
  data,
  layout,
  config,
  height = 320,
  className,
}: PlotlyChartProps): JSX.Element {
  const mergedLayout: Partial<Layout> = {
    ...PLOTLY_BASE_LAYOUT,
    ...layout,
    autosize: true,
    height,
    font: {
      ...PLOTLY_BASE_LAYOUT.font,
      ...layout?.font,
    },
    margin: {
      ...PLOTLY_BASE_LAYOUT.margin,
      ...layout?.margin,
    },
    xaxis: {
      ...PLOTLY_BASE_LAYOUT.xaxis,
      ...layout?.xaxis,
    },
    yaxis: {
      ...PLOTLY_BASE_LAYOUT.yaxis,
      ...layout?.yaxis,
    },
    legend: {
      ...PLOTLY_BASE_LAYOUT.legend,
      ...layout?.legend,
    },
    hoverlabel: {
      ...PLOTLY_BASE_LAYOUT.hoverlabel,
      ...layout?.hoverlabel,
    },
  };

  const mergedConfig: Partial<Config> = {
    displaylogo: false,
    responsive: true,
    modeBarButtonsToRemove: [
      "lasso2d",
      "select2d",
      "autoScale2d",
      "toggleSpikelines",
    ],
    ...config,
  };

  return (
    <div className={cn("w-full", className)}>
      <Plot
        data={data}
        layout={mergedLayout}
        config={mergedConfig}
        useResizeHandler
        style={{ width: "100%", height: `${height}px` }}
      />
    </div>
  );
}
