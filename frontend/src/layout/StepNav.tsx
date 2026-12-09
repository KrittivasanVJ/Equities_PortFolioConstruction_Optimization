/**
 * The step guide: the six steps in order, showing where the user is, what is done and what
 * opens once the portfolios are built.
 *
 * It can be docked: the guide then shrinks to a rail of step numbers (still links, each with
 * its title as a tooltip), and one button brings the full guide back.
 */
import { NavLink, useParams } from "react-router";
import { useAnalysis } from "../analysis/AnalysisContext";
import { Icon } from "../components/Icon";
import { STEPS } from "../content/steps";
import styles from "./StepNav.module.css";

interface StepNavProps {
  docked: boolean;
  onToggle: () => void;
}

const SHOW = "Show the guide";
const HIDE = "Dock the guide";

export function StepNav({ docked, onToggle }: StepNavProps) {
  const { result, stale } = useAnalysis();
  const current = Number(useParams().step ?? 1);

  const status = (step: (typeof STEPS)[number]) => {
    const locked = step.needsResult && !result;
    return { locked, done: step.number < current && !locked };
  };

  if (docked) {
    return (
      <nav aria-label="Steps" className={styles.rail}>
        <button
          type="button"
          className={styles.toggle}
          aria-label={SHOW}
          aria-expanded={false}
          title={SHOW}
          onClick={onToggle}
        >
          <Icon name="arrowRight" size={16} />
        </button>
        <ol className={styles.railList}>
          {STEPS.map((step) => {
            const { locked, done } = status(step);
            const label = locked
              ? `Step ${step.number}: ${step.title} (opens after step 2)`
              : `Step ${step.number}: ${step.title}`;
            return (
              <li key={step.number}>
                {locked ? (
                  <span
                    className={`${styles.railItem} ${styles.railLocked}`}
                    aria-disabled="true"
                    aria-label={label}
                    title={label}
                  >
                    {step.number}
                  </span>
                ) : (
                  <NavLink
                    to={`/step/${step.number}`}
                    aria-label={label}
                    title={label}
                    className={({ isActive }) =>
                      [styles.railItem, isActive && styles.railActive, done && styles.railDone]
                        .filter(Boolean)
                        .join(" ")
                    }
                  >
                    {done ? <Icon name="check" size={14} /> : step.number}
                  </NavLink>
                )}
              </li>
            );
          })}
        </ol>
      </nav>
    );
  }

  return (
    <nav aria-label="Steps">
      <div className={styles.headingRow}>
        <p className={styles.heading}>Guide</p>
        <button
          type="button"
          className={styles.toggle}
          aria-label={HIDE}
          aria-expanded={true}
          title={HIDE}
          onClick={onToggle}
        >
          <Icon name="arrowLeft" size={16} />
        </button>
      </div>
      <ol className={styles.list}>
        {STEPS.map((step) => {
          const { locked, done } = status(step);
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
