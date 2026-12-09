/**
 * The code of one call, full screen: on the left, where the call is made; on the right, how it
 * is handled. A switch shows the code itself (without its comments, with the calling line
 * marked) or an explanation of what each block does.
 *
 * Keys: → next call · ← previous call · Esc close.
 */
import { useId, useRef, useState } from "react";
import { CodePane } from "../code/CodePane";
import { tokenizeLines, withoutComments } from "../code/highlight";
import { Button } from "../components/Button";
import { SegmentedControl } from "../components/SegmentedControl";
import { BLOCKS, type BlockId } from "../content/architecture/blocks";
import {
  callsOf,
  LANES,
  type CallSite,
  type Flow,
  type LaneId,
} from "../content/architecture/flows";
import { CALL_WINDOW as TEXT } from "../content/architecture/page";
import { SOURCES } from "../content/architecture/sources";
import { useModal } from "../lib/useModal";
import styles from "./CallWindow.module.css";

type Mode = "code" | "explain";
const MODE_KEY = "equities.callWindowMode";

interface CallWindowProps {
  flow: Flow;
  /** The call shown: its index among the flow's calls. */
  index: number;
  onIndex: (index: number) => void;
  onClose: () => void;
}

const laneName = (id: LaneId) => LANES.find((lane) => lane.id === id)?.name ?? id;

export function CallWindow({ flow, index, onIndex, onClose }: CallWindowProps) {
  const calls = callsOf(flow);
  const call = calls[index];
  const last = calls.length - 1;
  const [mode, setMode] = useRememberedMode();
  const dialog = useRef<HTMLDivElement>(null);
  const titleId = useId();

  const go = (next: number) => onIndex(Math.max(0, Math.min(last, next)));
  useModal(dialog, onClose, (event) => {
    // The Code / Explanation switch uses the arrow keys itself.
    if (event.target instanceof Element && event.target.closest('[role="radiogroup"]')) return;
    if (event.key === "ArrowRight") go(index + 1);
    else if (event.key === "ArrowLeft") go(index - 1);
  });

  const request = call.kind === "request";
  const callerIds = [...new Set(call.caller.map((site) => site.block))];
  const marks = call.caller.map((site) => ({ block: SOURCES[site.block].name, text: site.line }));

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
        <div className={styles.heading} aria-live="polite">
          <p className={styles.eyebrow}>
            {flow.name} · call {index + 1} of {calls.length}
          </p>
          <h2 id={titleId} className={request ? styles.titleRequest : styles.title}>
            {call.label}
          </h2>
          <p className={styles.summary}>
            {laneName(call.from)} → {laneName(call.to)} · {call.caption}
          </p>
        </div>
        <div className={styles.actions}>
          <SegmentedControl<Mode>
            label="Show"
            size="sm"
            value={mode}
            onChange={setMode}
            options={[
              { value: "code", label: TEXT.modes.code },
              { value: "explain", label: TEXT.modes.explain },
            ]}
          />
          <Button size="sm" icon="cross" onClick={onClose}>
            Close
          </Button>
        </div>
      </header>

      <div className={styles.split}>
        <section className={styles.side} aria-label={request ? TEXT.requestCaller : TEXT.caller}>
          <p className={styles.sideLabel}>
            {request ? TEXT.requestCaller : `${TEXT.caller} · ${laneName(call.from)}`}
          </p>
          <div className={styles.content}>
            {mode === "code" ? (
              <CodePane
                key={`caller-${index}`}
                blocks={callerIds.map((id) => SOURCES[id])}
                current={marks}
                showComments={false}
              />
            ) : (
              <ExplainPane key={`caller-${index}`} ids={callerIds} sites={call.caller} />
            )}
          </div>
        </section>
        <section className={styles.side} aria-label={request ? TEXT.requestCallee : TEXT.callee}>
          <p className={styles.sideLabel}>
            {request ? TEXT.requestCallee : `${TEXT.callee} · ${laneName(call.to)}`}
          </p>
          <div className={styles.content}>
            {mode === "code" ? (
              <CodePane
                key={`callee-${index}`}
                blocks={call.callee.map((id) => SOURCES[id])}
                current={[]}
                showComments={false}
              />
            ) : (
              <ExplainPane key={`callee-${index}`} ids={call.callee} sites={[]} />
            )}
          </div>
        </section>
      </div>

      <footer className={styles.footer}>
        <Button size="sm" icon="arrowLeft" disabled={index === 0} onClick={() => go(index - 1)}>
          {TEXT.previous}
        </Button>
        <p className={styles.keys}>{TEXT.keys}</p>
        <Button
          size="sm"
          variant="primary"
          iconAfter="arrowRight"
          disabled={index === last}
          onClick={() => go(index + 1)}
        >
          {index < last ? `${TEXT.next}: ${calls[index + 1].label}` : TEXT.next}
        </Button>
      </footer>
    </div>
  );
}

/** What each block does, in words; for the calling side, the calling line comes first. */
function ExplainPane({ ids, sites }: { ids: BlockId[]; sites: CallSite[] }) {
  return (
    <div className={styles.explainPane}>
      {ids.map((id) => {
        const block = SOURCES[id];
        const { explain } = BLOCKS[id];
        const lines = block.source.split("\n");
        const callLines = sites
          .filter((site) => site.block === id)
          .map((site) => {
            const at = lines.findIndex((line) => line.includes(site.line));
            const tokens = withoutComments(tokenizeLines(lines[at], block.language)[0]) ?? [];
            return {
              number: block.startLine + at,
              code: tokens
                .map((t) => t.text)
                .join("")
                .trim(),
            };
          });
        return (
          <article key={id} className={styles.explainBlock}>
            <header className={styles.explainHeader}>
              <span className={styles.blockName}>{block.name}</span>
              <span>
                {block.file} · line {block.startLine}
              </span>
            </header>
            <div className={styles.explainBody}>
              {callLines.map((line) => (
                <div key={line.number} className={styles.callLine}>
                  <p className={styles.callLabel}>
                    {TEXT.theCall} · line {line.number}
                  </p>
                  <code className={styles.callCode}>{line.code}</code>
                </div>
              ))}
              <p className={styles.explainSummary}>{explain.summary}</p>
              {explain.steps.length > 0 && (
                <ol className={styles.steps}>
                  {explain.steps.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}

/** Code or explanation, remembered in localStorage for the next window. */
function useRememberedMode(): [Mode, (mode: Mode) => void] {
  const [mode, setMode] = useState<Mode>(() => {
    try {
      return window.localStorage.getItem(MODE_KEY) === "explain" ? "explain" : "code";
    } catch {
      return "code";
    }
  });
  const update = (next: Mode) => {
    setMode(next);
    try {
      window.localStorage.setItem(MODE_KEY, next);
    } catch {
      // Not remembering is harmless.
    }
  };
  return [mode, update];
}
