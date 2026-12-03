/**
 * The two ways a definition is offered:
 *
 *   <Term term="volatility">volatility</Term>   inline words with a dotted underline
 *   <HelpTip term="covariance" />               a small square "?" beside a heading or label
 *
 * Both open the same glossary entry on hover and on keyboard focus.
 */
import type { ReactNode } from "react";
import { GLOSSARY, type GlossaryKey } from "../content/glossary";
import styles from "./Help.module.css";
import { Popover, useHelpWindow } from "./Popover";

interface TermProps {
  term: GlossaryKey;
  children: ReactNode;
}

export function Term({ term, children }: TermProps) {
  const entry = GLOSSARY[term];
  const help = useHelpWindow<HTMLButtonElement>();
  return (
    <>
      <button type="button" className={styles.term} {...help.triggerProps}>
        {children}
      </button>
      <Popover id={help.id} anchor={help.anchor} open={help.open} title={entry.title}>
        {entry.body}
      </Popover>
    </>
  );
}

interface HelpTipProps {
  /** A glossary entry, or a custom `title` and `children`. */
  term?: GlossaryKey;
  title?: string;
  children?: ReactNode;
}

export function HelpTip({ term, title, children }: HelpTipProps) {
  const entry = term ? GLOSSARY[term] : undefined;
  const heading = title ?? entry?.title ?? "Help";
  const help = useHelpWindow<HTMLButtonElement>();
  return (
    <>
      <button
        type="button"
        className={styles.tip}
        aria-label={`What is ${heading}?`}
        {...help.triggerProps}
      >
        ?
      </button>
      <Popover id={help.id} anchor={help.anchor} open={help.open} title={heading}>
        {children ?? entry?.body}
      </Popover>
    </>
  );
}
