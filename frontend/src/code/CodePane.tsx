/**
 * Source code with line numbers, syntax colours and some lines marked: the left half of a code
 * window, and both halves of the Architecture page's call window. The first marked line is
 * scrolled into view whenever the marks change. Comments and docstrings can be hidden; the
 * line numbers still match the file, so a hidden stretch shows as a jump in the numbering.
 */
import { useEffect, useMemo, useRef } from "react";
import type { CodeBlock } from "../api/types";
import type { CodeLine } from "../content/codeTours";
import styles from "./CodePane.module.css";
import { tokenizeLines, withoutComments, type Language } from "./highlight";

/** A block of code; without a language it is the server's Python. */
export type PaneBlock = CodeBlock & { language?: Language };

interface CodePaneProps {
  blocks: PaneBlock[];
  /** The lines the current phase is about. */
  current: CodeLine[];
  showComments: boolean;
}

export function CodePane({ blocks, current, showComments }: CodePaneProps) {
  const pane = useRef<HTMLDivElement>(null);
  const highlighted = useMemo(() => markedLines(blocks, current), [blocks, current]);

  useEffect(() => {
    const first = pane.current?.querySelector<HTMLElement>(`.${styles.current}`);
    if (!first || !pane.current) return;
    const box = pane.current.getBoundingClientRect();
    const line = first.getBoundingClientRect();
    const target = pane.current.scrollTop + line.top - box.top - box.height / 3;
    pane.current.scrollTo({ top: Math.max(0, target), behavior: "smooth" });
  }, [highlighted, showComments]);

  return (
    <div ref={pane} className={styles.pane}>
      {blocks.map((block) => (
        <Block
          key={block.name}
          block={block}
          marked={highlighted.get(block.name)}
          showComments={showComments}
        />
      ))}
    </div>
  );
}

/** For each block, the indexes of the lines the phase highlights. */
function markedLines(blocks: PaneBlock[], current: CodeLine[]): Map<string, Set<number>> {
  const marked = new Map<string, Set<number>>();
  for (const { block, text } of current) {
    const source = blocks.find((b) => b.name === block)?.source;
    const index = source?.split("\n").findIndex((line) => line.includes(text)) ?? -1;
    if (index < 0) continue;
    if (!marked.has(block)) marked.set(block, new Set());
    marked.get(block)?.add(index);
  }
  return marked;
}

interface BlockProps {
  block: PaneBlock;
  marked?: Set<number>;
  showComments: boolean;
}

function Block({ block, marked, showComments }: BlockProps) {
  const lines = useMemo(
    () => tokenizeLines(block.source, block.language),
    [block.source, block.language],
  );
  const shown = useMemo(
    () => (showComments ? lines : lines.map(withoutComments)),
    [lines, showComments],
  );
  const last = block.startLine + lines.length - 1;
  return (
    <figure className={styles.block}>
      <figcaption className={styles.file}>
        <span className={styles.name}>{block.name}</span>
        <span>
          {block.file} ·{" "}
          {last === block.startLine ? `line ${last}` : `lines ${block.startLine}–${last}`}
        </span>
      </figcaption>
      <pre className={styles.code}>
        <code>
          {shown.map((tokens, i) =>
            tokens === null ? null : (
              <span key={i} className={marked?.has(i) ? styles.current : styles.line}>
                <span className={styles.lineNumber} aria-hidden="true">
                  {block.startLine + i}
                </span>
                <span className={styles.text}>
                  {tokens.map((token, j) => (
                    <span key={j} className={styles[token.kind]}>
                      {token.text}
                    </span>
                  ))}
                </span>
              </span>
            ),
          )}
        </code>
      </pre>
    </figure>
  );
}
