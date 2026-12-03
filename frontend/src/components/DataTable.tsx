import type { ReactNode } from "react";
import styles from "./DataTable.module.css";

export interface Column<Row> {
  key: string;
  header: ReactNode;
  /** Numbers are right-aligned so their digits line up. */
  align?: "left" | "right";
  render: (row: Row, index: number) => ReactNode;
}

interface DataTableProps<Row> {
  columns: Column<Row>[];
  rows: Row[];
  rowKey: (row: Row, index: number) => string;
  caption?: string;
  /** Rows to emphasise, e.g. the selected portfolio. */
  highlight?: (row: Row, index: number) => boolean;
}

/** A plain, readable table: bold header, hairline rows, aligned numbers. */
export function DataTable<Row>({ columns, rows, rowKey, caption, highlight }: DataTableProps<Row>) {
  return (
    <div className={styles.scroll}>
      <table className={`${styles.table} tabular`}>
        {caption && <caption className="visually-hidden">{caption}</caption>}
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={column.align === "right" ? styles.right : undefined}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr
              key={rowKey(row, index)}
              className={highlight?.(row, index) ? styles.highlight : undefined}
            >
              {columns.map((column) => (
                <td
                  key={column.key}
                  className={column.align === "right" ? styles.right : undefined}
                >
                  {column.render(row, index)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
