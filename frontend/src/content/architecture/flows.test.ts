/**
 * The detailed diagram must match the code: every call names a line that exists, and every
 * request's method and path are the ones its endpoint and its API-client function declare.
 */
import { describe, expect, it } from "vitest";
import { BLOCKS, type BlockId } from "./blocks";
import { COMPONENTS, CONNECTIONS } from "./components";
import { callsOf, FLOWS, LANES, lanesOf, type LaneId } from "./flows";
import { SOURCES } from "./sources";

const sourceOf = (id: BlockId) => SOURCES[id].source;

/** "POST /api/analysis", as declared by an APIRouter prefix and an @router decorator. */
function declaredRoute(blocks: BlockId[]): string | null {
  const code = blocks.map(sourceOf).join("\n");
  const prefix = /APIRouter\(prefix="([^"]*)"/.exec(code)?.[1];
  const route = /@router\.(get|post)\("([^"]*)"/.exec(code);
  if (prefix === undefined || !route) return null;
  return `${route[1].toUpperCase()} ${prefix}${route[2]}`;
}

describe("architecture blocks", () => {
  it("every block has its code and an explanation", () => {
    for (const [id, entry] of Object.entries(BLOCKS)) {
      expect(SOURCES[id as BlockId], `${id} has no code`).toBeDefined();
      expect(entry.explain.summary.length, `${id} has no summary`).toBeGreaterThan(0);
    }
  });

  it("every block is shown somewhere", () => {
    const used = new Set(
      FLOWS.flatMap((flow) =>
        callsOf(flow).flatMap((call) => [...call.callee, ...call.caller.map((s) => s.block)]),
      ),
    );
    for (const id of Object.keys(BLOCKS)) expect(used.has(id as BlockId), id).toBe(true);
  });
});

describe("architecture flows", () => {
  it("have unique ids", () => {
    expect(new Set(FLOWS.map((flow) => flow.id)).size).toBe(FLOWS.length);
  });

  for (const flow of FLOWS) {
    describe(flow.name, () => {
      const calls = callsOf(flow);

      it("starts with a heading, and every arrow joins known lanes", () => {
        expect(flow.items[0].kind).toBe("phase");
        const lanes = new Set<LaneId>(LANES.map((lane) => lane.id));
        for (const item of flow.items) {
          if (item.kind === "phase") continue;
          expect(lanes.has(item.from) && lanes.has(item.to), item.label).toBe(true);
        }
        expect(lanesOf(flow).length).toBeGreaterThanOrEqual(3);
      });

      it("names, for every call, a line that exists exactly once in its block", () => {
        for (const call of calls) {
          expect(call.callee.length, call.label).toBeGreaterThan(0);
          for (const site of call.caller) {
            const lines = sourceOf(site.block)
              .split("\n")
              .filter((line) => line.includes(site.line));
            expect(lines, `${call.label}: "${site.line}" in ${site.block}`).toHaveLength(1);
          }
        }
      });

      it("makes exactly one HTTP request, from the API client to an endpoint", () => {
        const requests = calls.filter((call) => call.kind === "request");
        expect(requests).toHaveLength(1);
        const [request] = requests;
        expect(request.from).toBe("client");
        expect(request.to).toBe("router");
        expect(request.label).toBe(`${flow.method} ${flow.path}`);
        // The endpoint that handles it declares exactly this method and path …
        expect(declaredRoute(request.callee)).toBe(request.label);
      });

      it("calls the API through the client function for that method and path", () => {
        // … and the browser's api.* wrapper sends the same method to the same path.
        const wrappers = calls
          .flatMap((call) => call.callee)
          .filter((id) => id.startsWith("client.") && id !== "client.request");
        expect(wrappers).toHaveLength(1);
        const code = sourceOf(wrappers[0]);
        expect(code).toContain(`"${flow.method}"`);
        expect(code).toContain(flow.path.replace("{topic}", "${topic}"));
      });
    });
  }
});

describe("architecture components", () => {
  it("connect known components and point at known lanes", () => {
    const lanes = new Set(LANES.map((lane) => lane.id));
    for (const { from, to } of CONNECTIONS) {
      expect(COMPONENTS[from]).toBeDefined();
      expect(COMPONENTS[to]).toBeDefined();
    }
    for (const component of Object.values(COMPONENTS)) {
      for (const lane of component.lanes) expect(lanes.has(lane)).toBe(true);
    }
  });
});
