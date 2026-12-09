/**
 * A full-screen window that shows how the server computes one step of the analysis: its source
 * code on the left, an animation of the same computation (with the user's numbers) on the
 * right. The highlighted code line follows the animation, phase by phase.
 *
 * Keys: → next phase · ← previous phase · Space play or pause · Esc close.
 */
import { useCallback, useEffect, useId, useRef, useState, type ComponentType } from "react";
import { useAnalysis } from "../analysis/AnalysisContext";
import { ApiError, api } from "../api/client";
import type { CodeTopic, SourceCode } from "../api/types";
import { Button } from "../components/Button";
import { LoadingBar } from "../components/LoadingBar";
import { CODE_TOURS } from "../content/codeTours";
import { useModal } from "../lib/useModal";
import { ChecksAnimation } from "./animations/ChecksAnimation";
import { FactorsAnimation } from "./animations/FactorsAnimation";
import { GmvpAnimation } from "./animations/GmvpAnimation";
import { MeanVarianceAnimation } from "./animations/MeanVarianceAnimation";
import { MinNormAnimation } from "./animations/MinNormAnimation";
import { MomentsAnimation } from "./animations/MomentsAnimation";
import { PipelineAnimation } from "./animations/PipelineAnimation";
import { ReturnsAnimation } from "./animations/ReturnsAnimation";
import type { AnimationProps } from "./animations/types";
import { CodePane } from "./CodePane";
import styles from "./CodeWindow.module.css";

/** How long each phase plays before the next one starts. */
const PHASE_MS = 5600;
const COMMENTS_KEY = "equities.codeComments";

const ANIMATIONS: Record<Exclude<CodeTopic, "pipeline">, ComponentType<AnimationProps>> = {
  returns: ReturnsAnimation,
  moments: MomentsAnimation,
  factors: FactorsAnimation,
  gmvp: GmvpAnimation,
  "mean-variance": MeanVarianceAnimation,
  "min-norm": MinNormAnimation,
  checks: ChecksAnimation,
};

interface CodeWindowProps {
  topic: CodeTopic;
  onClose: () => void;
}

export function CodeWindow({ topic, onClose }: CodeWindowProps) {
  const tour = CODE_TOURS[topic];
  const last = tour.phases.length - 1;
  const { result, selection, inputs } = useAnalysis();
  const source = useSource(topic);
  const [phase, setPhase] = useState(0);
  const [playing, setPlaying] = useState(() => !prefersReducedMotion());
  const [showComments, setShowComments] = useRememberedFlag(COMMENTS_KEY, true);
  const dialog = useRef<HTMLDivElement>(null);
  const titleId = useId();

  const go = useCallback(
    (next: number) => {
      setPlaying(false);
      setPhase(Math.max(0, Math.min(last, next)));
    },
    [last],
  );
  const togglePlay = useCallback(() => {
    if (!playing && phase === last) setPhase(0); // "Replay" from the start
    setPlaying(!playing);
  }, [playing, phase, last]);

  // Autoplay: move on one phase at a time and stop after the last.
  useEffect(() => {
    if (!playing) return;
    if (phase === last) {
      const stop = window.setTimeout(() => setPlaying(false), PHASE_MS);
      return () => window.clearTimeout(stop);
    }
    const timer = window.setTimeout(() => setPhase(phase + 1), PHASE_MS);
    return () => window.clearTimeout(timer);
  }, [playing, phase, last]);

  useModal(dialog, onClose, (event) => {
    if (event.key === "ArrowRight") go(phase + 1);
    else if (event.key === "ArrowLeft") go(phase - 1);
    else if (event.key === " " && !(event.target instanceof HTMLButtonElement)) {
      event.preventDefault(); // Space on a button presses it; elsewhere it plays or pauses
      togglePlay();
    }
  });

  const current = tour.phases[phase];
  const Animation = topic === "pipeline" ? null : ANIMATIONS[topic];

  return (
    <div
      ref={dialog}
      className={styles.window}
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      tabIndex={-1}
    >
      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>Show the code</p>
          <h2 id={titleId} className={styles.title}>
            {tour.title}
          </h2>
          <p className={styles.summary}>{tour.summary}</p>
        </div>
        <Button size="sm" icon="cross" onClick={onClose}>
          Close
        </Button>
      </header>

      <div className={styles.split}>
        <section className={styles.codeSide} aria-label="The code, as it runs on the server">
          <div className={styles.sideBar}>
            <p className={styles.sideLabel}>The code · as it runs on the server</p>
            <button
              type="button"
              className={styles.commentsToggle}
              aria-pressed={showComments}
              onClick={() => setShowComments(!showComments)}
            >
              Comments: {showComments ? "shown" : "hidden"}
            </button>
          </div>
          {source.code ? (
            <CodePane
              blocks={source.code.blocks}
              current={current.lines}
              showComments={showComments}
            />
          ) : (
            <div className={styles.waiting}>
              {source.error ?? <LoadingBar label="Loading the code from the server…" />}
            </div>
          )}
        </section>

        <section className={styles.animationSide} aria-label="What the code does, step by step">
          <p className={styles.sideLabel}>What it does · with your numbers</p>
          <div className={styles.stage}>
            {topic === "pipeline" ? (
              <PipelineAnimation result={result} inputs={inputs} phase={phase} />
            ) : result && Animation ? (
              <Animation result={result} selection={selection} phase={phase} />
            ) : (
              <p className={styles.waiting}>Build the portfolios first (step 2).</p>
            )}
          </div>
          <div className={styles.caption} aria-live="polite">
            <p className={styles.phaseCount}>
              Step {phase + 1} of {tour.phases.length}
            </p>
            <h3 className={styles.phaseTitle}>{current.title}</h3>
            <p className={styles.phaseText}>{current.text}</p>
          </div>
          <span
            key={`${phase}-${playing}`}
            className={playing ? styles.timerRunning : styles.timer}
            style={{ animationDuration: `${PHASE_MS}ms` }}
          />
          <div className={styles.controls}>
            <Button size="sm" icon="arrowLeft" onClick={() => go(phase - 1)} disabled={phase === 0}>
              Back
            </Button>
            <Button
              size="sm"
              variant="primary"
              icon={playing ? "pause" : "play"}
              onClick={togglePlay}
            >
              {playing ? "Pause" : phase === last ? "Replay" : "Play"}
            </Button>
            <Button
              size="sm"
              iconAfter="arrowRight"
              onClick={() => go(phase + 1)}
              disabled={phase === last}
            >
              Next
            </Button>
            <ol className={styles.steps} aria-label="Steps">
              {tour.phases.map((p, i) => (
                <li key={p.title}>
                  <button
                    type="button"
                    className={
                      i === phase ? styles.stepCurrent : i < phase ? styles.stepDone : styles.step
                    }
                    aria-label={`Step ${i + 1}: ${p.title}`}
                    aria-current={i === phase ? "step" : undefined}
                    onClick={() => go(i)}
                  />
                </li>
              ))}
            </ol>
          </div>
        </section>
      </div>
    </div>
  );
}

/** The topic's source code from the API (loaded once per window). */
function useSource(topic: CodeTopic): { code: SourceCode | null; error: string | null } {
  const [state, setState] = useState<{ code: SourceCode | null; error: string | null }>({
    code: null,
    error: null,
  });
  useEffect(() => {
    let current = true;
    api.source(topic).then(
      (code) => current && setState({ code, error: null }),
      (reason: unknown) =>
        current &&
        setState({
          code: null,
          error: reason instanceof ApiError ? reason.message : "The code could not be loaded.",
        }),
    );
    return () => {
      current = false;
    };
  }, [topic]);
  return state;
}

/** A yes/no preference remembered in localStorage. */
function useRememberedFlag(key: string, initial: boolean): [boolean, (value: boolean) => void] {
  const [value, setValue] = useState(() => {
    try {
      const stored = window.localStorage.getItem(key);
      return stored === null ? initial : stored === "true";
    } catch {
      return initial;
    }
  });
  const update = (next: boolean) => {
    setValue(next);
    try {
      window.localStorage.setItem(key, String(next));
    } catch {
      // Not remembering is harmless.
    }
  };
  return [value, update];
}

function prefersReducedMotion(): boolean {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
}
