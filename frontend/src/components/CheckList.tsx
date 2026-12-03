import type { Check } from "../api/types";
import styles from "./CheckList.module.css";
import { Icon } from "./Icon";

interface CheckListProps {
  checks: Check[];
  /** Shown above the list, e.g. "Verified by the server". */
  heading?: string;
}

/**
 * Verification indicators. Each check is a property the portfolio must satisfy by its formula
 * (weights sum to 1, exposures equal e_k, ...), measured on the actual numbers.
 */
export function CheckList({ checks, heading = "Verification" }: CheckListProps) {
  const passed = checks.filter((check) => check.passed).length;
  const allPassed = passed === checks.length;
  return (
    <div className={styles.wrapper}>
      <p className={styles.summary}>
        <span className={allPassed ? styles.badgeGood : styles.badgeBad}>
          <Icon name={allPassed ? "check" : "cross"} size={14} />
        </span>
        {heading}: {passed} of {checks.length} checks passed
      </p>
      <ul className={styles.list}>
        {checks.map((check) => (
          <li key={check.label} className={styles.item}>
            <span className={check.passed ? styles.good : styles.bad}>
              <Icon name={check.passed ? "check" : "cross"} size={16} />
              <span className="visually-hidden">{check.passed ? "Passed" : "Failed"}</span>
            </span>
            <span className={styles.label}>{check.label}</span>
            <span className={`${styles.detail} tabular`}>{check.detail}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
