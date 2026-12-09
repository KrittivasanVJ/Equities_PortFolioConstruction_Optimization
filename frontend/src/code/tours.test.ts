/**
 * Every line a tour highlights must exist, exactly once, in the real Python function it
 * names. The Python files are read straight from the repository.
 */
import { describe, expect, it } from "vitest";
import { CODE_TOURS } from "../content/codeTours";

const PYTHON = {
  ...import.meta.glob("../../../src/portfolio_lib/*.py", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
  ...import.meta.glob("../../../backend/portfolio_api/*.py", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
} as Record<string, string>;

/** The lines of a Python function, or of a method written as "Class.method". */
function functionLines(name: string): string[] {
  const [owner, method] = name.includes(".") ? name.split(".") : [null, name];
  for (const source of Object.values(PYTHON)) {
    const lines = source.split("\n");
    const from = owner ? lines.findIndex((line) => line.startsWith(`class ${owner}`)) : 0;
    if (from < 0) continue;
    const start = lines.findIndex(
      (line, i) => i >= from && line.trim().startsWith(`def ${method}(`),
    );
    if (start < 0) continue;
    const indent = lines[start].search(/\S/);
    const inside = (line: string) =>
      !line.trim() ||
      line.search(/\S/) > indent ||
      (line.search(/\S/) === indent && line.trim().startsWith(")")); // end of a long signature
    let end = start + 1;
    while (end < lines.length && inside(lines[end])) end++;
    return lines.slice(start, end);
  }
  throw new Error(`No Python function named ${name}`);
}

describe("code tours", () => {
  it("found the Python sources", () => {
    expect(Object.keys(PYTHON).length).toBeGreaterThan(10);
  });

  for (const [topic, tour] of Object.entries(CODE_TOURS)) {
    it(`${topic}: every highlighted line exists exactly once`, () => {
      expect(tour.phases.length).toBeGreaterThanOrEqual(3);
      for (const phase of tour.phases) {
        for (const { block, text } of phase.lines) {
          const matches = functionLines(block).filter((line) => line.includes(text));
          expect(matches, `${topic} / ${phase.title}: "${text}" in ${block}`).toHaveLength(1);
        }
      }
    });
  }
});
