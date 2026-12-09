import { useState, type ReactNode } from "react";
import type { GlossaryKey } from "../content/glossary";
import styles from "./ChartCard.module.css";
import { Panel } from "./Panel";
import { SegmentedControl } from "./SegmentedControl";

interface ChartCardProps {
  title: ReactNode;
  help?: GlossaryKey;
  subtitle?: ReactNode;
  /** The legend, shown above the chart (required whenever a chart has two or more series). */
  legend?: ReactNode;
  /** Controls that change what the chart and the table show, above both. */
  toolbar?: ReactNode;
  chart: ReactNode;
  /** The same values as a table: the accessible twin of the chart. */
  table: ReactNode;
  /** A short reading guide under the chart. */
  footer?: ReactNode;
}

/** A chart with a "Chart | Table" switch, so every value can be read without the picture. */
export function ChartCard({
  title,
  help,
  subtitle,
  legend,
  toolbar,
  chart,
  table,
  footer,
}: ChartCardProps) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <Panel
      title={title}
      help={help}
      subtitle={subtitle}
      actions={
        <SegmentedControl
          label="Show as"
          size="sm"
          value={view}
          onChange={setView}
          options={[
            { value: "chart", label: "Chart" },
            { value: "table", label: "Table" },
          ]}
        />
      }
    >
      {toolbar && <div className={styles.toolbar}>{toolbar}</div>}
      {view === "chart" ? (
        <>
          {legend && <div className={styles.legend}>{legend}</div>}
          {chart}
        </>
      ) : (
        table
      )}
      {footer && <p className={styles.footer}>{footer}</p>}
    </Panel>
  );
}

export interface LegendItem {
  label: string;
  color: string;
  /** Mirrors the mark: a square for bars and cells, a line for lines, a dot for points. */
  shape: "square" | "line" | "dot";
}

export function Legend({ items }: { items: LegendItem[] }) {
  return (
    <ul className={styles.legendList}>
      {items.map((item) => (
        <li key={item.label} className={styles.legendItem}>
          <span
            className={`${styles.swatch} ${styles[item.shape]}`}
            style={{ background: item.color }}
            aria-hidden="true"
          />
          {item.label}
        </li>
      ))}
    </ul>
  );
}
