/**
 * View 2: one request at a time, drawn as the method calls it sets off. Selecting a call opens
 * the call window, which shows where the call is made and how it is handled.
 */
import { useRef, useState, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { Button } from "../components/Button";
import { COMPONENTS, type ComponentId } from "../content/architecture/components";
import { FLOWS, type Flow, type LaneId } from "../content/architecture/flows";
import { ARCHITECTURE_PAGE as TEXT } from "../content/architecture/page";
import { CallWindow } from "./CallWindow";
import styles from "./RequestsView.module.css";
import { SequenceDiagram } from "./SequenceDiagram";

interface RequestsViewProps {
  flow: Flow;
  /** The component chosen in view 1, whose lanes are highlighted. */
  focus: ComponentId | null;
  onFlow: (id: string) => void;
  onClearFocus: () => void;
}

export function RequestsView({ flow, focus, onFlow, onClearFocus }: RequestsViewProps) {
  const [open, setOpen] = useState<number | null>(null);
  const highlight = new Set<LaneId>(focus ? COMPONENTS[focus].lanes : []);

  const close = () => {
    const last = open;
    setOpen(null);
    // Back to the row of the last call shown, so the keyboard continues from there.
    requestAnimationFrame(() =>
      document.querySelector<HTMLElement>(`[data-call="${last}"]`)?.focus(),
    );
  };

  return (
    <>
      <RequestPicker value={flow.id} onChange={onFlow} />

      <section className={styles.panel}>
        <header className={styles.header}>
          <div className={styles.titleBlock}>
            <p className={styles.route}>
              <span className={styles.method}>{flow.method}</span>
              <span className={styles.path}>{flow.path}</span>
            </p>
            <h2 className={styles.title}>{flow.name}</h2>
            <p className={styles.summary}>{flow.summary}</p>
          </div>
          <dl className={styles.trigger}>
            <dt>{TEXT.trigger}</dt>
            <dd>{flow.trigger}</dd>
          </dl>
        </header>

        <div className={styles.bar}>
          <p className={styles.hint}>{TEXT.requestsHint}</p>
          <ul className={styles.legend} aria-label="Legend">
            <li>
              <span className={styles.legendCall} aria-hidden="true" />
              {TEXT.legend.call}
            </li>
            <li>
              <span className={styles.legendRequest} aria-hidden="true" />
              {TEXT.legend.request}
            </li>
            <li>
              <span className={styles.legendReply} aria-hidden="true" />
              {TEXT.legend.reply}
            </li>
          </ul>
          {focus && (
            <Button size="sm" variant="quiet" icon="cross" onClick={onClearFocus}>
              {COMPONENTS[focus].name} highlighted
            </Button>
          )}
        </div>

        <SequenceDiagram flow={flow} highlight={highlight} onOpen={setOpen} />
      </section>

      {open !== null &&
        createPortal(
          <CallWindow flow={flow} index={open} onIndex={setOpen} onClose={close} />,
          document.body,
        )}
    </>
  );
}

const ARROW_STEPS: Record<string, number> = {
  ArrowRight: 1,
  ArrowDown: 1,
  ArrowLeft: -1,
  ArrowUp: -1,
};

/** The six requests, as a radio group: Tab enters it, the arrow keys move the choice. */
function RequestPicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKeyDown = (event: KeyboardEvent, index: number) => {
    const step = ARROW_STEPS[event.key] ?? 0;
    if (!step) return;
    event.preventDefault();
    const next = (index + step + FLOWS.length) % FLOWS.length;
    onChange(FLOWS[next].id);
    refs.current[next]?.focus();
  };

  return (
    <div role="radiogroup" aria-label={TEXT.requestPicker} className={styles.picker}>
      {FLOWS.map((flow, index) => {
        const selected = flow.id === value;
        return (
          <button
            key={flow.id}
            ref={(element) => {
              refs.current[index] = element;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            tabIndex={selected ? 0 : -1}
            className={selected ? styles.optionSelected : styles.option}
            onClick={() => onChange(flow.id)}
            onKeyDown={(event) => onKeyDown(event, index)}
          >
            <span className={styles.optionName}>{flow.name}</span>
            <span className={styles.optionRoute}>
              {flow.method} {flow.path}
            </span>
          </button>
        );
      })}
    </div>
  );
}
