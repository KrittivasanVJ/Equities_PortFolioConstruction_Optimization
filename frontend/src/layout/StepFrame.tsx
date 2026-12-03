/**
 * The common structure of every step:
 *
 *   Step 3 of 6
 *   Look at the data                              ← title
 *   [ What we do ]  [ Why it matters ]            ← the guide, always visible
 *   … the step's content …
 *   [‹ Back]                          [Next ›]    ← one primary action
 */
import type { ReactNode } from "react";
import { useNavigate } from "react-router";
import { useAnalysis } from "../analysis/AnalysisContext";
import { Button } from "../components/Button";
import { Notice } from "../components/Notice";
import { STEP_COUNT, STEPS } from "../content/steps";
import styles from "./StepFrame.module.css";

interface StepFrameProps {
  number: number;
  children: ReactNode;
  /** Replaces the default "Next" action (e.g. "Build the portfolios" in step 2). */
  primary?: { label: string; onClick: () => void; disabled?: boolean; busy?: boolean };
  /** Disables the default "Next" action, with a reason shown beside it. */
  blocked?: string;
}

export function StepFrame({ number, children, primary, blocked }: StepFrameProps) {
  const step = STEPS[number - 1];
  const navigate = useNavigate();
  const { stale } = useAnalysis();
  const isLast = number === STEP_COUNT;

  return (
    <article className={styles.frame}>
      <header className={styles.header}>
        <p className={styles.eyebrow}>
          Step {number} of {STEP_COUNT}
        </p>
        <h1 className={styles.title}>{step.title}</h1>
        <div className={styles.guide}>
          <div className={styles.guideItem}>
            <p className={styles.guideLabel}>What we do</p>
            <p>{step.what}</p>
          </div>
          <div className={styles.guideItem}>
            <p className={styles.guideLabel}>Why it matters</p>
            <p>{step.why}</p>
          </div>
        </div>
      </header>

      {stale && step.needsResult && (
        <Notice
          level="warning"
          title="These results are for your previous inputs"
          action={
            <Button size="sm" variant="secondary" onClick={() => navigate("/step/2")}>
              Rebuild in step 2
            </Button>
          }
        >
          You changed the stocks, dates or factor model after building the portfolios.
        </Notice>
      )}

      <div className={styles.content}>{children}</div>

      <footer className={styles.footer}>
        {number > 1 ? (
          <Button icon="arrowLeft" onClick={() => navigate(`/step/${number - 1}`)}>
            Back
          </Button>
        ) : (
          <span />
        )}
        <div className={styles.forward}>
          {blocked && <span className={styles.blocked}>{blocked}</span>}
          {primary ? (
            <Button
              variant="primary"
              iconAfter="arrowRight"
              onClick={primary.onClick}
              disabled={primary.disabled || primary.busy}
            >
              {primary.busy ? "Working…" : primary.label}
            </Button>
          ) : (
            !isLast && (
              <Button
                variant="primary"
                iconAfter="arrowRight"
                disabled={Boolean(blocked)}
                onClick={() => navigate(`/step/${number + 1}`)}
              >
                Next: {STEPS[number].title}
              </Button>
            )
          )}
        </div>
      </footer>
    </article>
  );
}
