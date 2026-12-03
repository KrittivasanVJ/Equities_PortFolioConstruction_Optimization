/**
 * The step guide: the six steps in order, showing where the user is, what is done and what
 * opens once the portfolios are built.
 */
import { NavLink, useParams } from "react-router";
import { useAnalysis } from "../analysis/AnalysisContext";
import { Icon } from "../components/Icon";
import { STEPS } from "../content/steps";
import styles from "./StepNav.module.css";

export function StepNav() {
  const { result, stale } = useAnalysis();
  const current = Number(useParams().step ?? 1);

  return (
    <nav aria-label="Steps">
      <p className={styles.heading}>Guide</p>
      <ol className={styles.list}>
        {STEPS.map((step) => {
          const locked = step.needsResult && !result;
          const done = step.number < current && !locked;
          const content = (
            <>
              <span className={styles.number} aria-hidden="true">
                {done ? <Icon name="check" size={14} /> : step.number}
              </span>
              <span className={styles.text}>
                <span className={styles.title}>{step.title}</span>
                <span className={styles.hint}>{locked ? "Opens after step 2" : step.hint}</span>
              </span>
            </>
          );
          return (
            <li key={step.number}>
              {locked ? (
                <span className={`${styles.item} ${styles.locked}`} aria-disabled="true">
                  {content}
                </span>
              ) : (
                <NavLink
                  to={`/step/${step.number}`}
                  className={({ isActive }) =>
                    [styles.item, isActive && styles.active, done && styles.done]
                      .filter(Boolean)
                      .join(" ")
                  }
                >
                  {content}
                </NavLink>
              )}
            </li>
          );
        })}
      </ol>
      {stale && (
        <p className={styles.stale}>The inputs changed. Rebuild in step 2 to update steps 3–6.</p>
      )}
    </nav>
  );
}
