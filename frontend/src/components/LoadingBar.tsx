import styles from "./LoadingBar.module.css";

/** An indeterminate progress bar with a plain-language label of what is happening. */
export function LoadingBar({ label }: { label: string }) {
  return (
    <div className={styles.wrapper} role="status" aria-live="polite">
      <div className={styles.track} aria-hidden="true">
        <div className={styles.indicator} />
      </div>
      <span className={styles.label}>{label}</span>
    </div>
  );
}
