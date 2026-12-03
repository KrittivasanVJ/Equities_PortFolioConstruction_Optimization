import type { ReactNode } from "react";
import type { GlossaryKey } from "../content/glossary";
import { HelpTip } from "./Help";
import styles from "./Panel.module.css";

interface PanelProps {
  title?: ReactNode;
  /** Glossary entry explaining the panel's subject, shown as a "?" beside the title. */
  help?: GlossaryKey;
  subtitle?: ReactNode;
  /** Controls aligned to the right of the title (toggles, small buttons). */
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}

/** A square white card: the container for every block of content. */
export function Panel({ title, help, subtitle, actions, children, className }: PanelProps) {
  return (
    <section className={[styles.panel, className].filter(Boolean).join(" ")}>
      {(title || actions) && (
        <header className={styles.header}>
          <div>
            {title && (
              <h3 className={styles.title}>
                {title}
                {help && <HelpTip term={help} />}
              </h3>
            )}
            {subtitle && <p className={styles.subtitle}>{subtitle}</p>}
          </div>
          {actions && <div className={styles.actions}>{actions}</div>}
        </header>
      )}
      <div className={styles.body}>{children}</div>
    </section>
  );
}
