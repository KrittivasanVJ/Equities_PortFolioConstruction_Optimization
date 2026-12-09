/**
 * "Guideline": every requirement of the project guideline, where the application meets it,
 * the code that computes it, and the corrections made to the printed formulas.
 */
import { useId, useRef } from "react";
import { useNavigate } from "react-router";
import { CodeButton } from "../code/CodeButton";
import { Button } from "../components/Button";
import { Icon } from "../components/Icon";
import { GUIDELINE, GUIDELINE_NOTE, GUIDELINE_TITLE } from "../content/guideline";
import { STEPS } from "../content/steps";
import { useModal } from "../lib/useModal";
import styles from "./GuidelineWindow.module.css";

export function GuidelineWindow({ onClose }: { onClose: () => void }) {
  const panel = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const navigate = useNavigate();
  useModal(panel, onClose);

  const goTo = (step: number) => {
    onClose();
    navigate(`/step/${step}`);
  };

  return (
    <div className={styles.backdrop}>
      <div
        ref={panel}
        className={styles.window}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
      >
        <header className={styles.header}>
          <div>
            <p className={styles.eyebrow}>Project guideline</p>
            <h2 id={titleId} className={styles.title}>
              How the app meets every requirement
            </h2>
            <p className={styles.source}>{GUIDELINE_TITLE}</p>
          </div>
          <Button size="sm" icon="cross" onClick={onClose}>
            Close
          </Button>
        </header>

        <ol className={styles.items}>
          {GUIDELINE.map((item) => (
            <li key={item.requirement} className={styles.item}>
              <span className={styles.tick} aria-label="Met">
                <Icon name="check" size={16} />
              </span>
              <div className={styles.body}>
                <p className={styles.requirement}>{item.requirement}</p>
                <p className={styles.met}>{item.met}</p>
                {item.correction && (
                  <p className={styles.correction}>
                    <strong>Correction. </strong>
                    {item.correction}
                  </p>
                )}
                <div className={styles.actions}>
                  <Button
                    size="sm"
                    variant="quiet"
                    iconAfter="arrowRight"
                    onClick={() => goTo(item.step)}
                  >
                    Step {item.step} · {STEPS[item.step - 1].title}
                  </Button>
                  {item.code && <CodeButton topic={item.code} />}
                </div>
              </div>
            </li>
          ))}
        </ol>
        <p className={styles.note}>{GUIDELINE_NOTE}</p>
      </div>
    </div>
  );
}
