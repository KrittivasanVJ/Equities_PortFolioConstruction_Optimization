/**
 * View 1: the components, where each one runs, and how they are connected. Selecting a
 * component shows what it does; components that appear in the detailed diagram offer a way
 * to see their calls there.
 *
 * The drawing is one SVG on a fixed grid (1200 × 608 units), scaled to the page's width.
 */
import { useId, type KeyboardEvent } from "react";
import { Button } from "../components/Button";
import { COMPONENTS, CONNECTIONS, type ComponentId } from "../content/architecture/components";
import { ZONES } from "../content/architecture/flows";
import { ARCHITECTURE_PAGE as TEXT } from "../content/architecture/page";
import styles from "./ComponentsView.module.css";

interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

const WIDTH = 1200;
const HEIGHT = 608;

const ZONE_RECTS: (Rect & { label: string })[] = [
  { label: ZONES.browser, x: 16, y: 64, w: 232, h: 200 },
  { label: ZONES.server, x: 304, y: 16, w: 648, h: 576 },
  { label: ZONES.internet, x: 992, y: 16, w: 192, h: 576 },
];

/** The api container: FastAPI, the engine and the factor file run inside it. */
const CONTAINER: Rect & { label: string } = {
  label: "api container · Python 3.12",
  x: 512,
  y: 64,
  w: 416,
  h: 400,
};

const BOXES: Record<ComponentId, Rect> = {
  web: { x: 32, y: 112, w: 200, h: 128 },
  netlify: { x: 32, y: 376, w: 200, h: 80 },
  caddy: { x: 328, y: 112, w: 136, h: 128 },
  fastapi: { x: 536, y: 112, w: 368, h: 128 },
  engine: { x: 536, y: 272, w: 368, h: 80 },
  factors: { x: 536, y: 376, w: 368, h: 64 },
  postgres: { x: 536, y: 496, w: 368, h: 80 },
  yahoo: { x: 1008, y: 272, w: 160, h: 80 },
};

interface LinkGeometry {
  from: [number, number];
  to: [number, number];
  /** Where the label sits, beside the line (none: the boxes say it). */
  label: { x: number; y: number; anchor: "start" | "middle" } | null;
}

/** Every arrow goes from one box edge to another; keyed "from-to" as in CONNECTIONS. */
const LINKS: Record<string, LinkGeometry> = {
  "netlify-web": { from: [132, 376], to: [132, 240], label: { x: 142, y: 316, anchor: "start" } },
  "web-caddy": { from: [232, 176], to: [328, 176], label: { x: 276, y: 166, anchor: "middle" } },
  "caddy-fastapi": {
    from: [464, 176],
    to: [536, 176],
    label: { x: 488, y: 166, anchor: "middle" },
  },
  "fastapi-engine": {
    from: [720, 240],
    to: [720, 272],
    label: { x: 732, y: 261, anchor: "start" },
  },
  "engine-factors": {
    from: [720, 352],
    to: [720, 376],
    label: { x: 732, y: 368, anchor: "start" },
  },
  // FastAPI and the engine share one process; its database connection leaves the container.
  "fastapi-postgres": {
    from: [720, 464],
    to: [720, 496],
    label: { x: 732, y: 485, anchor: "start" },
  },
  "engine-yahoo": { from: [904, 312], to: [1008, 312], label: null },
};

const ORDER = Object.keys(BOXES) as ComponentId[];

interface ComponentsViewProps {
  selected: ComponentId | null;
  onSelect: (id: ComponentId | null) => void;
  onShowCalls: (id: ComponentId) => void;
}

export function ComponentsView({ selected, onSelect, onShowCalls }: ComponentsViewProps) {
  const marker = useId().replace(/:/g, "");
  const toggle = (id: ComponentId) => onSelect(selected === id ? null : id);
  const onKey = (event: KeyboardEvent, id: ComponentId) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      toggle(id);
    }
  };
  const info = selected ? COMPONENTS[selected] : null;
  const connections = selected
    ? CONNECTIONS.filter((c) => c.from === selected || c.to === selected)
    : [];

  return (
    <section className={styles.panel}>
      <p className={styles.hint}>{TEXT.componentsHint}</p>
      <div className={styles.scroller}>
        <svg
          className={styles.svg}
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          role="group"
          aria-label="The application's components and how they are connected"
        >
          <defs>
            <marker
              id={`${marker}-ink`}
              viewBox="0 0 10 10"
              refX="10"
              refY="5"
              markerUnits="userSpaceOnUse"
              markerWidth="11"
              markerHeight="11"
              orient="auto"
            >
              <path d="M0 0L10 5L0 10z" className={styles.head} />
            </marker>
            <marker
              id={`${marker}-accent`}
              viewBox="0 0 10 10"
              refX="10"
              refY="5"
              markerUnits="userSpaceOnUse"
              markerWidth="11"
              markerHeight="11"
              orient="auto"
            >
              <path d="M0 0L10 5L0 10z" className={styles.headActive} />
            </marker>
          </defs>

          {ZONE_RECTS.map((zone) => (
            <g key={zone.label}>
              <rect x={zone.x} y={zone.y} width={zone.w} height={zone.h} className={styles.zone} />
              <text x={zone.x + 16} y={zone.y + 24} className={styles.zoneLabel}>
                {zone.label}
              </text>
            </g>
          ))}
          <rect
            x={CONTAINER.x}
            y={CONTAINER.y}
            width={CONTAINER.w}
            height={CONTAINER.h}
            className={styles.container}
          />
          <text x={CONTAINER.x + 16} y={CONTAINER.y + 24} className={styles.containerLabel}>
            {CONTAINER.label}
          </text>

          {CONNECTIONS.map((connection) => {
            const key = `${connection.from}-${connection.to}`;
            const link = LINKS[key];
            if (!link) return null;
            const active = selected === connection.from || selected === connection.to;
            return (
              <g key={key} className={active ? styles.linkActive : styles.link}>
                <line
                  x1={link.from[0]}
                  y1={link.from[1]}
                  x2={link.to[0]}
                  y2={link.to[1]}
                  markerEnd={`url(#${marker}-${active ? "accent" : "ink"})`}
                />
                {link.label && (
                  <text x={link.label.x} y={link.label.y} textAnchor={link.label.anchor}>
                    {connection.label}
                  </text>
                )}
              </g>
            );
          })}

          {ORDER.map((id) => {
            const box = BOXES[id];
            const component = COMPONENTS[id];
            const isSelected = selected === id;
            return (
              <g
                key={id}
                className={isSelected ? styles.nodeSelected : styles.node}
                role="button"
                tabIndex={0}
                aria-pressed={isSelected}
                aria-label={`${component.name}, ${component.where}`}
                onClick={() => toggle(id)}
                onKeyDown={(event) => onKey(event, id)}
              >
                <rect x={box.x} y={box.y} width={box.w} height={box.h} className={styles.box} />
                <text x={box.x + 16} y={box.y + 30} className={styles.boxTitle}>
                  {component.name}
                </text>
                {component.box.map((line, i) => (
                  <text
                    key={line}
                    x={box.x + 16}
                    y={box.y + 52 + i * 20}
                    className={styles.boxLine}
                  >
                    {line}
                  </text>
                ))}
              </g>
            );
          })}
        </svg>
      </div>

      <div className={info ? styles.details : undefined} aria-live="polite">
        {info && selected && (
          <>
            <div className={styles.detailsMain}>
              <p className={styles.where}>{info.where}</p>
              <h2 className={styles.name}>{info.name}</h2>
              <p className={styles.description}>{info.description}</p>
              <ul className={styles.facts}>
                {info.facts.map((fact) => (
                  <li key={fact}>{fact}</li>
                ))}
              </ul>
            </div>
            <div className={styles.detailsSide}>
              <p className={styles.sideLabel}>{TEXT.connectedTo}</p>
              <ul className={styles.connections}>
                {connections.map((c) => {
                  const other = c.from === selected ? c.to : c.from;
                  return (
                    <li key={`${c.from}-${c.to}`}>
                      <button
                        type="button"
                        className={styles.connection}
                        onClick={() => onSelect(other)}
                      >
                        <span className={styles.connectionName}>{COMPONENTS[other].name}</span>
                        <span className={styles.connectionLabel}>{c.label}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
              {info.lanes.length > 0 && (
                <Button
                  size="sm"
                  variant="primary"
                  iconAfter="arrowRight"
                  onClick={() => onShowCalls(selected)}
                >
                  {TEXT.componentsLanes}
                </Button>
              )}
            </div>
          </>
        )}
      </div>
    </section>
  );
}
