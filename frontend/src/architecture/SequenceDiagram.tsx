/**
 * One request as a sequence diagram: a column (lane) per layer of the application, and one
 * row per call, top to bottom in the order the calls happen.
 *
 *   solid arrow        a method call (a numbered button: it opens the call's code)
 *   thick blue arrow   the HTTP request, from the browser to the server
 *   loop               a call within the same layer
 *   dashed arrow       an answer travelling back
 *
 * Arrows run between the centres of their lanes; a label starts at the arrow's tail. The lane
 * headings stay at the top of the window while the page scrolls.
 */
import type { CSSProperties } from "react";
import { Icon } from "../components/Icon";
import {
  lanesOf,
  ZONES,
  type Call,
  type Flow,
  type Lane,
  type LaneId,
  type Reply,
  type ZoneId,
} from "../content/architecture/flows";
import styles from "./SequenceDiagram.module.css";

interface SequenceDiagramProps {
  flow: Flow;
  /** Lanes to emphasise (those of the component chosen in view 1). */
  highlight: Set<LaneId>;
  /** A call was selected: its index among the flow's calls. */
  onOpen: (index: number) => void;
}

/** Consecutive lanes of the same zone, for the zone headings above the lanes. */
function zoneSpans(lanes: Lane[]): { zone: ZoneId; start: number; span: number }[] {
  const spans: { zone: ZoneId; start: number; span: number }[] = [];
  lanes.forEach((lane, i) => {
    const last = spans[spans.length - 1];
    if (last && last.zone === lane.zone) last.span += 1;
    else spans.push({ zone: lane.zone, start: i, span: 1 });
  });
  return spans;
}

interface Geometry {
  direction: "right" | "left" | "self";
  /** Where the arrow is drawn, in % of the diagram's width. */
  arrow: CSSProperties;
  /** Where the label goes: it starts at the arrow's tail. */
  label: CSSProperties;
}

function geometry(lanes: Lane[], from: LaneId, to: LaneId): Geometry {
  const n = lanes.length;
  const centre = (id: LaneId) => ((lanes.findIndex((lane) => lane.id === id) + 0.5) / n) * 100;
  const tail = centre(from);
  const head = centre(to);
  if (from === to) {
    return {
      direction: "self",
      arrow: { left: `${tail}%` },
      label: { marginLeft: `calc(${tail}% + 44px)`, maxWidth: `calc(${100 - tail}% - 44px)` },
    };
  }
  if (head > tail) {
    return {
      direction: "right",
      arrow: { left: `${tail}%`, width: `${head - tail}%` },
      label: { marginLeft: `calc(${tail}% + 6px)`, maxWidth: `calc(${100 - tail}% - 6px)` },
    };
  }
  return {
    direction: "left",
    arrow: { left: `${head}%`, width: `${tail - head}%` },
    label: {
      marginLeft: "auto",
      marginRight: `calc(${100 - tail}% + 6px)`,
      maxWidth: `calc(${tail}% - 6px)`,
    },
  };
}

export function SequenceDiagram({ flow, highlight, onOpen }: SequenceDiagramProps) {
  const lanes = lanesOf(flow);
  const columns: CSSProperties = { gridTemplateColumns: `repeat(${lanes.length}, minmax(0, 1fr))` };
  const laneName = (id: LaneId) => lanes.find((lane) => lane.id === id)?.name ?? id;
  let count = 0;

  return (
    <div className={styles.scroller}>
      <div className={styles.diagram}>
        <div className={styles.head}>
          <div className={styles.zones} style={columns}>
            {zoneSpans(lanes).map((span) => (
              <p
                key={span.zone}
                className={styles.zone}
                style={{ gridColumn: `${span.start + 1} / span ${span.span}` }}
              >
                {ZONES[span.zone]}
              </p>
            ))}
          </div>
          <div className={styles.lanes} style={columns}>
            {lanes.map((lane) => (
              <div
                key={lane.id}
                className={highlight.has(lane.id) ? styles.laneHighlighted : styles.lane}
              >
                <span className={styles.laneName}>{lane.name}</span>
                <span className={styles.laneDetail}>{lane.detail}</span>
              </div>
            ))}
          </div>
        </div>

        <div className={styles.body}>
          <div className={styles.lifelines} aria-hidden="true">
            {lanes.map((lane, i) => (
              <span
                key={lane.id}
                className={highlight.has(lane.id) ? styles.lifelineHighlighted : styles.lifeline}
                style={{ left: `${((i + 0.5) / lanes.length) * 100}%` }}
              />
            ))}
          </div>

          {flow.items.map((item, i) => {
            if (item.kind === "phase") {
              return (
                <h3 key={`phase-${i}`} className={styles.phase}>
                  <span>{item.title}</span>
                </h3>
              );
            }
            if (item.kind === "reply")
              return <ReplyRow key={`reply-${i}`} reply={item} lanes={lanes} />;
            const index = count;
            count += 1;
            return (
              <CallRow
                key={`call-${i}`}
                call={item}
                number={index + 1}
                lanes={lanes}
                description={`${laneName(item.from)} to ${laneName(item.to)}`}
                onOpen={() => onOpen(index)}
                index={index}
              />
            );
          })}
        </div>
      </div>
    </div>
  );
}

interface CallRowProps {
  call: Call;
  number: number;
  index: number;
  lanes: Lane[];
  description: string;
  onOpen: () => void;
}

function CallRow({ call, number, index, lanes, description, onOpen }: CallRowProps) {
  const shape = geometry(lanes, call.from, call.to);
  const request = call.kind === "request";
  return (
    <button
      type="button"
      className={request ? styles.requestRow : styles.callRow}
      data-call={index}
      aria-label={`${number}. ${call.label}: ${call.caption}. ${description}. Show the code.`}
      onClick={onOpen}
    >
      <span
        className={shape.direction === "left" ? styles.labelReversed : styles.label}
        style={shape.label}
      >
        <span className={styles.number}>{number}</span>
        <span className={styles.text}>
          <span className={styles.code}>
            {call.label}
            <Icon name="code" size={14} className={styles.codeIcon} />
          </span>
          <span className={styles.caption}>{call.caption}</span>
        </span>
      </span>
      {shape.direction === "self" ? (
        <span className={styles.loop} style={shape.arrow} />
      ) : (
        <span
          className={shape.direction === "right" ? styles.arrowRight : styles.arrowLeft}
          style={shape.arrow}
        />
      )}
    </button>
  );
}

function ReplyRow({ reply, lanes }: { reply: Reply; lanes: Lane[] }) {
  const shape = geometry(lanes, reply.from, reply.to);
  return (
    <div className={styles.replyRow}>
      <span
        className={shape.direction === "left" ? styles.labelReversed : styles.label}
        style={shape.label}
      >
        <span className={styles.text}>
          <span className={styles.replyLabel}>{reply.label}</span>
          <span className={styles.caption}>{reply.caption}</span>
        </span>
      </span>
      <span
        className={shape.direction === "left" ? styles.arrowLeft : styles.arrowRight}
        style={shape.arrow}
      />
    </div>
  );
}
