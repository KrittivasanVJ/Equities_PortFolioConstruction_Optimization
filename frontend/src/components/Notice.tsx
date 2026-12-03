import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon";
import styles from "./Notice.module.css";

type Level = "info" | "warning" | "critical" | "success";

const ICONS: Record<Level, IconName> = {
  info: "info",
  warning: "warning",
  critical: "cross",
  success: "check",
};

interface NoticeProps {
  level: Level;
  title?: string;
  children: ReactNode;
  /** An optional button that resolves the notice (e.g. "Run again"). */
  action?: ReactNode;
}

/** A message banner. The icon and the title always say what kind of message it is. */
export function Notice({ level, title, children, action }: NoticeProps) {
  return (
    <div
      className={`${styles.notice} ${styles[level]}`}
      role={level === "critical" ? "alert" : "status"}
    >
      <span className={styles.icon}>
        <Icon name={ICONS[level]} size={16} />
      </span>
      <div className={styles.text}>
        {title && <p className={styles.title}>{title}</p>}
        <div>{children}</div>
      </div>
      {action && <div className={styles.action}>{action}</div>}
    </div>
  );
}
