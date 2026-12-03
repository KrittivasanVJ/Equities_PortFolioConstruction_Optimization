import { Children, type CSSProperties, type ReactNode } from "react";
import styles from "./StatTile.module.css";

interface StatTileProps {
  /** What the number is (usually a <Term> so it can be explained). */
  label: ReactNode;
  value: ReactNode;
  /** One short line of context, e.g. "per year, in-sample". */
  caption?: ReactNode;
}

/** One headline number. Tiles sit in a row (`StatRow`) and share one height. */
export function StatTile({ label, value, caption }: StatTileProps) {
  return (
    <div className={styles.tile}>
      <div className={styles.label}>{label}</div>
      <div className={styles.value}>{value}</div>
      {caption && <div className={styles.caption}>{caption}</div>}
    </div>
  );
}

/** Columns for `count` tiles: at most four across, and full rows wherever possible. */
function balancedColumns(count: number): number {
  if (count <= 4) return Math.max(1, count);
  if (count % 4 === 0) return 4;
  return count % 3 === 0 ? 3 : 4;
}

/**
 * A row of tiles in balanced columns: eight tiles form two rows of four and six form two rows
 * of three, instead of leaving a lone tile or two on a last row.
 */
export function StatRow({ children }: { children: ReactNode }) {
  const columns = balancedColumns(Children.count(children));
  return (
    <div className={styles.row} style={{ "--columns": columns } as CSSProperties}>
      {children}
    </div>
  );
}
