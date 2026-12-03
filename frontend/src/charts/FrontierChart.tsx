/**
 * Risk (volatility) against reward (expected return), both per year and in-sample.
 *
 *   blue line       the efficient frontier: the mean-variance portfolios for every λ
 *   grey squares    random fully invested portfolios — none lies above the frontier
 *   black squares   the individual stocks
 *   labelled marks  the GMVP, the equal-weight benchmark and the selected portfolio
 *
 * The view is framed on the stocks and the labelled portfolios. The most aggressive (highly
 * leveraged) part of the frontier continues past the edge and is clipped there.
 * Hovering finds the nearest labelled point or frontier point, so small marks are easy to read.
 */
import { useState, type PointerEvent } from "react";
import { percent, riskAversion } from "../lib/format";
import { placeLabels, type LabelRequest } from "../lib/labels";
import { linearScale, niceTicks } from "../lib/scale";
import { useElementWidth } from "../lib/useElementWidth";
import styles from "./Chart.module.css";
import { ChartTooltip, type TooltipRow } from "./ChartTooltip";

export interface RiskReturn {
  volatility: number;
  expectedReturn: number;
}

export interface MarkedPoint extends RiskReturn {
  label: string;
  kind: "stock" | "gmvp" | "equal" | "selected";
}

interface FrontierChartProps {
  /** Mean-variance portfolios along the λ grid. */
  frontier: (RiskReturn & { riskAversion: number })[];
  random: RiskReturn[];
  points: MarkedPoint[];
  height?: number;
}

const MARGIN = { top: 20, right: 28, bottom: 48, left: 60 };
const HOVER_RADIUS = 36;
const PADDING = 1.12; // headroom around the framed points

const MARK_STYLE: Record<MarkedPoint["kind"], { size: number; fill: string; stroke: string }> = {
  stock: { size: 8, fill: "var(--color-ink)", stroke: "var(--color-surface)" },
  equal: { size: 11, fill: "var(--color-surface)", stroke: "var(--color-ink)" },
  gmvp: { size: 12, fill: "var(--color-ink)", stroke: "var(--color-surface)" },
  selected: { size: 14, fill: "var(--color-accent)", stroke: "var(--color-surface)" },
};

// Labels of the portfolios are placed first, so they get the clearest positions.
const LABEL_PRIORITY: Record<MarkedPoint["kind"], number> = {
  selected: 0,
  gmvp: 1,
  equal: 2,
  stock: 3,
};
const PORTFOLIO_FONT = "700 14px 'IBM Plex Sans'";
const STOCK_FONT = "700 13px 'IBM Plex Sans'";

type Hovered =
  | { type: "point"; point: MarkedPoint; px: number; py: number }
  | { type: "frontier"; index: number; px: number; py: number };

export function FrontierChart({ frontier, random, points, height = 440 }: FrontierChartProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [hovered, setHovered] = useState<Hovered | null>(null);

  // ---- scales
  const framing = points.length > 0 ? points : frontier;
  const xMax = Math.max(...framing.map((p) => p.volatility)) * PADDING;
  const returns = framing.map((p) => p.expectedReturn);
  const yHi = Math.max(0.05, Math.max(...returns) * PADDING);
  const yLo = Math.min(0, Math.min(...returns) * PADDING);
  const x = linearScale([0, xMax], [MARGIN.left, width - MARGIN.right]);
  const y = linearScale([yLo, yHi], [height - MARGIN.bottom, MARGIN.top]);
  const xTicks = niceTicks(0, xMax, 6);
  const yTicks = niceTicks(yLo, yHi, 6);
  const plot = {
    x0: MARGIN.left,
    y0: MARGIN.top,
    x1: width - MARGIN.right,
    y1: height - MARGIN.bottom,
  };
  const inView = (p: RiskReturn) =>
    p.volatility <= xMax && p.expectedReturn >= yLo && p.expectedReturn <= yHi;
  const visibleFrontier = frontier.filter(inView);

  const frontierPath = frontier
    .map(
      (p, i) =>
        `${i === 0 ? "M" : "L"}${x(p.volatility).toFixed(1)},${y(p.expectedReturn).toFixed(1)}`,
    )
    .join("");

  // ---- labels
  const ordered = [...points].sort((a, b) => LABEL_PRIORITY[a.kind] - LABEL_PRIORITY[b.kind]);
  const requests: LabelRequest[] = ordered.map((p) => ({
    key: `${p.kind}-${p.label}`,
    text: p.label,
    cx: x(p.volatility),
    cy: y(p.expectedReturn),
    size: MARK_STYLE[p.kind].size,
    font: p.kind === "stock" ? STOCK_FONT : PORTFOLIO_FONT,
  }));
  const labels = new Map(placeLabels(requests, plot).map((l) => [l.key, l]));

  // ---- hover: the nearest labelled point, otherwise the nearest frontier point
  const onMove = (event: PointerEvent<SVGRectElement>) => {
    const rect = event.currentTarget.ownerSVGElement!.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    const distance = (p: RiskReturn) => Math.hypot(x(p.volatility) - px, y(p.expectedReturn) - py);

    const point = nearest(points, distance);
    if (point) {
      setHovered({ type: "point", point, px: x(point.volatility), py: y(point.expectedReturn) });
      return;
    }
    const onFrontier = nearest(visibleFrontier, distance);
    setHovered(
      onFrontier
        ? {
            type: "frontier",
            index: frontier.indexOf(onFrontier),
            px: x(onFrontier.volatility),
            py: y(onFrontier.expectedReturn),
          }
        : null,
    );
  };

  const tooltip = hovered && tooltipContent(hovered, frontier);

  return (
    <div ref={ref} className={styles.container}>
      <svg
        className={styles.svg}
        width={width}
        height={height}
        role="img"
        aria-label="Efficient frontier: expected return against volatility"
      >
        <defs>
          <clipPath id="frontier-plot">
            <rect
              x={plot.x0}
              y={plot.y0}
              width={Math.max(0, plot.x1 - plot.x0)}
              height={plot.y1 - plot.y0}
            />
          </clipPath>
        </defs>

        {/* grid and axes */}
        {xTicks.map((t) => (
          <g key={`x${t}`}>
            <line className={styles.gridline} x1={x(t)} x2={x(t)} y1={plot.y0} y2={plot.y1} />
            <text className={styles.tick} x={x(t)} y={plot.y1 + 18} textAnchor="middle">
              {percent(t, 0)}
            </text>
          </g>
        ))}
        {yTicks.map((t) => (
          <g key={`y${t}`}>
            <line
              className={t === 0 ? styles.axis : styles.gridline}
              x1={plot.x0}
              x2={plot.x1}
              y1={y(t)}
              y2={y(t)}
            />
            <text
              className={styles.tick}
              x={plot.x0 - 10}
              y={y(t)}
              textAnchor="end"
              dominantBaseline="central"
            >
              {percent(t, 0)}
            </text>
          </g>
        ))}
        <text
          className={styles.axisTitle}
          x={(plot.x0 + plot.x1) / 2}
          y={height - 8}
          textAnchor="middle"
        >
          Volatility (risk), per year
        </text>
        <text
          className={styles.axisTitle}
          transform={`translate(14 ${(plot.y0 + plot.y1) / 2}) rotate(-90)`}
          textAnchor="middle"
        >
          Expected return, per year
        </text>

        {/* data: random portfolios, then the frontier, then the labelled points */}
        <g clipPath="url(#frontier-plot)">
          {random.filter(inView).map((p, i) => (
            <rect
              key={i}
              x={x(p.volatility) - 2}
              y={y(p.expectedReturn) - 2}
              width={4}
              height={4}
              fill="var(--color-deemphasis)"
            />
          ))}
          <path
            d={frontierPath}
            fill="none"
            stroke="var(--color-positive)"
            strokeWidth={2.5}
            strokeLinejoin="round"
          />
        </g>

        {ordered.map((point) => {
          const mark = MARK_STYLE[point.kind];
          const cx = x(point.volatility);
          const cy = y(point.expectedReturn);
          const label = labels.get(`${point.kind}-${point.label}`);
          return (
            <g key={`${point.kind}-${point.label}`}>
              <rect
                x={cx - mark.size / 2}
                y={cy - mark.size / 2}
                width={mark.size}
                height={mark.size}
                fill={mark.fill}
                stroke={mark.stroke}
                strokeWidth={2}
              />
              {label && (
                <text
                  className={point.kind === "stock" ? styles.pointLabel : styles.portfolioLabel}
                  x={label.x}
                  y={label.y}
                  textAnchor={label.anchor}
                  dominantBaseline="central"
                >
                  {point.label}
                </text>
              )}
            </g>
          );
        })}

        {hovered && (
          <rect
            x={hovered.px - 9}
            y={hovered.py - 9}
            width={18}
            height={18}
            fill="none"
            stroke="var(--color-ink)"
            strokeWidth={2}
          />
        )}
        <rect
          className={styles.hit}
          x={plot.x0}
          y={plot.y0}
          width={Math.max(0, plot.x1 - plot.x0)}
          height={plot.y1 - plot.y0}
          onPointerMove={onMove}
          onPointerLeave={() => setHovered(null)}
        />
      </svg>
      {hovered && tooltip && (
        <ChartTooltip
          x={hovered.px}
          y={hovered.py}
          containerWidth={width}
          title={tooltip.title}
          rows={tooltip.rows}
        />
      )}
    </div>
  );
}

/** The item closest to the pointer, if it is within the hover radius. */
function nearest<P extends RiskReturn>(items: P[], distance: (p: RiskReturn) => number): P | null {
  let best: P | null = null;
  let bestDistance = HOVER_RADIUS;
  for (const item of items) {
    const d = distance(item);
    if (d < bestDistance) {
      best = item;
      bestDistance = d;
    }
  }
  return best;
}

function tooltipContent(
  hovered: Hovered,
  frontier: FrontierChartProps["frontier"],
): { title: string; rows: TooltipRow[] } {
  const point = hovered.type === "point" ? hovered.point : frontier[hovered.index];
  const rows: TooltipRow[] = [
    { value: percent(point.expectedReturn), label: "expected return a year" },
    { value: percent(point.volatility), label: "volatility a year" },
  ];
  if (hovered.type === "frontier") {
    return {
      title: `Mean-variance, λ = ${riskAversion(frontier[hovered.index].riskAversion)}`,
      rows,
    };
  }
  return { title: hovered.point.label, rows };
}
