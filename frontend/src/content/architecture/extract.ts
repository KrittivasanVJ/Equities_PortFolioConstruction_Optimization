/**
 * Copies one function (or class, or line) out of a source file, for the Architecture page.
 *
 * A block is found by a piece of text that occurs on exactly one line of its file, usually the
 * line that defines the function. From that line:
 *
 *   Python      the decorators just above it, and every following line indented further
 *               (blank lines inside are kept, trailing ones dropped);
 *   TypeScript  every line up to the first one at the same indentation that starts with "}";
 *   either      up to the first line containing `end`, when the spec gives one.
 *
 * The block is dedented, and `startLine` is the number of its first line in the file, so the
 * line numbers shown next to the code match the file.
 */
import type { Language } from "../../code/highlight";

export interface BlockSpec {
  /** Shown above the code, e.g. "fetch_returns" or "AnalysisProvider · run". */
  name: string;
  /** Path from the repository root, e.g. "src/portfolio_lib/returns.py". */
  file: string;
  /** Text that occurs on exactly one line of the file: the block's first line. */
  start: string;
  /** Text on the block's last line, for blocks the indentation rule cannot end (one-liners). */
  end?: string;
}

export interface SourceBlock {
  name: string;
  file: string;
  language: Language;
  /** Line number of the block's first line in its file (1-based). */
  startLine: number;
  source: string;
}

export function languageOf(file: string): Language {
  return file.endsWith(".py") ? "python" : "typescript";
}

const indentOf = (line: string) => line.search(/\S/);

export function extractBlock(text: string, spec: BlockSpec): SourceBlock {
  const lines = text.split("\n");
  const hits = lines.flatMap((line, i) => (line.includes(spec.start) ? [i] : []));
  if (hits.length !== 1) {
    throw new Error(`${spec.file}: "${spec.start}" is on ${hits.length} lines, not exactly one.`);
  }
  const language = languageOf(spec.file);
  const at = hits[0];
  const indent = indentOf(lines[at]);
  let first = at;
  let last = at;

  if (spec.end !== undefined) {
    const end = spec.end;
    last = lines.findIndex((line, i) => i >= at && line.includes(end));
  } else if (language === "python") {
    while (
      first > 0 &&
      indentOf(lines[first - 1]) === indent &&
      lines[first - 1].trim().startsWith("@")
    ) {
      first -= 1;
    }
    for (let i = at + 1; i < lines.length; i++) {
      const line = lines[i];
      if (!line.trim()) continue;
      const own = indentOf(line);
      // A line at the same indentation that closes a long signature, e.g. ") -> Session:".
      if (own > indent || (own === indent && /^[)\]]/.test(line.trim()))) last = i;
      else break;
    }
  } else {
    last = lines.findIndex(
      (line, i) => i > at && indentOf(line) === indent && line.trim().startsWith("}"),
    );
  }
  if (last < 0) throw new Error(`${spec.file}: no end found for "${spec.start}".`);

  const block = lines.slice(first, last + 1);
  const margin = Math.min(...block.filter((line) => line.trim()).map(indentOf));
  return {
    name: spec.name,
    file: spec.file,
    language,
    startLine: first + 1,
    source: block.map((line) => line.slice(margin)).join("\n"),
  };
}
