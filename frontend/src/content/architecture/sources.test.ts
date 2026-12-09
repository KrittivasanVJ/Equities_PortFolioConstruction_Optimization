/**
 * Copies every block the Architecture page shows out of the repository's own files, and keeps
 * `sources.generated.json` equal to that copy.
 *
 * The test fails when a function shown on the page has changed. Then, in frontend/, run
 *
 *     npx vitest run -u src/content/architecture
 *
 * to refresh the copy (and check that the explanations in blocks.ts still describe the code).
 */
import { describe, expect, it } from "vitest";
import { BLOCKS } from "./blocks";
import { extractBlock } from "./extract";

// Paths are relative to this file: ../../ is frontend/src, ../../../../ the repository root.
const FILES = import.meta.glob(
  [
    "../../../../backend/portfolio_api/*.py",
    "../../../../backend/portfolio_api/routers/*.py",
    "../../../../src/portfolio_lib/*.py",
    "../../api/*.ts",
    "../../analysis/*.tsx",
    "../../auth/*.tsx",
    "../../code/*.tsx",
    "../../pages/*.tsx",
    "../../steps/*.tsx",
  ],
  { query: "?raw", import: "default", eager: true },
) as Record<string, string>;

/** "../../api/client.ts" → "frontend/src/api/client.ts"; "../../../../src/…" → "src/…". */
function repositoryPath(key: string): string {
  const root = "../../../../";
  return key.startsWith(root)
    ? key.slice(root.length)
    : `frontend/src/${key.slice("../../".length)}`;
}

const BY_PATH = new Map(Object.entries(FILES).map(([key, text]) => [repositoryPath(key), text]));

describe("architecture sources", () => {
  it("found the repository's files", () => {
    expect(BY_PATH.has("backend/portfolio_api/routers/analysis.py")).toBe(true);
    expect(BY_PATH.has("src/portfolio_lib/returns.py")).toBe(true);
    expect(BY_PATH.has("frontend/src/api/client.ts")).toBe(true);
  });

  it("every block is found exactly once in its file", () => {
    for (const [id, { spec }] of Object.entries(BLOCKS)) {
      const text = BY_PATH.get(spec.file);
      expect(text, `${id}: no file ${spec.file}`).toBeDefined();
      const block = extractBlock(text ?? "", spec);
      expect(block.source.trim().length, `${id} is empty`).toBeGreaterThan(0);
    }
  });

  it("sources.generated.json is an exact copy of the blocks", async () => {
    const sources = Object.fromEntries(
      Object.entries(BLOCKS).map(([id, { spec }]) => [
        id,
        extractBlock(BY_PATH.get(spec.file) ?? "", spec),
      ]),
    );
    await expect(`${JSON.stringify(sources, null, 2)}\n`).toMatchFileSnapshot(
      "./sources.generated.json",
    );
  });
});
