/**
 * Placing text labels next to chart markers without overlaps.
 *
 * Each label tries four positions around its marker (right, left, above, below) and takes the
 * first that touches no other marker or label and stays inside the plot. Labels are placed in
 * priority order, so the important ones (the portfolios) get the best positions.
 */

export interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface LabelRequest {
  key: string;
  text: string;
  /** Marker centre and size, in pixels. */
  cx: number;
  cy: number;
  size: number;
  /** CSS font shorthand used to measure the text, e.g. "700 13px IBM Plex Sans". */
  font: string;
}

export interface PlacedLabel {
  key: string;
  x: number;
  y: number;
  anchor: "start" | "middle" | "end";
}

const GAP = 6;
const LINE_HEIGHT = 15;

let context: CanvasRenderingContext2D | null = null;

/** Width of `text` in pixels when drawn in `font`. */
export function measureText(text: string, font: string): number {
  if (!context) context = document.createElement("canvas").getContext("2d");
  if (!context) return text.length * 8;
  context.font = font;
  return context.measureText(text).width;
}

const overlaps = (a: Box, b: Box) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

const inside = (a: Box, bounds: Box) =>
  a.x0 >= bounds.x0 && a.x1 <= bounds.x1 && a.y0 >= bounds.y0 && a.y1 <= bounds.y1;

function candidates(request: LabelRequest, width: number): (PlacedLabel & { box: Box })[] {
  const { key, cx, cy, size } = request;
  const half = size / 2 + GAP;
  const h = LINE_HEIGHT / 2;
  return [
    {
      key,
      x: cx + half,
      y: cy,
      anchor: "start",
      box: { x0: cx + half, x1: cx + half + width, y0: cy - h, y1: cy + h },
    },
    {
      key,
      x: cx - half,
      y: cy,
      anchor: "end",
      box: { x0: cx - half - width, x1: cx - half, y0: cy - h, y1: cy + h },
    },
    {
      key,
      x: cx,
      y: cy - half - h,
      anchor: "middle",
      box: { x0: cx - width / 2, x1: cx + width / 2, y0: cy - half - 2 * h, y1: cy - half },
    },
    {
      key,
      x: cx,
      y: cy + half + h,
      anchor: "middle",
      box: { x0: cx - width / 2, x1: cx + width / 2, y0: cy + half, y1: cy + half + 2 * h },
    },
  ];
}

/** Positions for every label, in the order given (earlier requests have priority). */
export function placeLabels(requests: LabelRequest[], bounds: Box): PlacedLabel[] {
  const taken: Box[] = requests.map((r) => ({
    x0: r.cx - r.size / 2,
    x1: r.cx + r.size / 2,
    y0: r.cy - r.size / 2,
    y1: r.cy + r.size / 2,
  }));
  const placed: PlacedLabel[] = [];
  for (const request of requests) {
    const options = candidates(request, measureText(request.text, request.font));
    const score = (option: { box: Box }) =>
      taken.filter((box) => overlaps(box, option.box)).length +
      (inside(option.box, bounds) ? 0 : 10);
    // The first option without conflicts, otherwise the one with the fewest.
    const best = options.reduce((a, b) => (score(b) < score(a) ? b : a));
    taken.push(best.box);
    placed.push({ key: best.key, x: best.x, y: best.y, anchor: best.anchor });
  }
  return placed;
}
