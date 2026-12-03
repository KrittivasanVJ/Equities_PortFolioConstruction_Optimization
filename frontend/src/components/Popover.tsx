/**
 * Hover/focus help windows.
 *
 * `useHelpWindow` gives any element the behaviour: open on mouse hover and on keyboard focus,
 * close on mouse leave, blur or Escape. `Popover` draws the window in a portal with fixed
 * positioning, so a scrolling container never clips it, and flips it above the anchor when
 * there is no room below.
 */
import { useCallback, useEffect, useId, useLayoutEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import styles from "./Popover.module.css";

const WIDTH = 340;
const GAP = 10;
const MARGIN = 12;

export function useHelpWindow<T extends HTMLElement>() {
  const id = useId();
  const [anchor, setAnchor] = useState<T | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const show = useCallback(() => setOpen(true), []);
  const hide = useCallback(() => setOpen(false), []);

  return {
    id,
    open,
    anchor,
    /** Spread onto the element that opens the window. */
    triggerProps: {
      ref: setAnchor,
      onMouseEnter: show,
      onMouseLeave: hide,
      onFocus: show,
      onBlur: hide,
      "aria-describedby": open ? id : undefined,
    },
  };
}

interface PopoverProps {
  id: string;
  anchor: HTMLElement | null;
  open: boolean;
  title?: string;
  children: ReactNode;
}

interface Position {
  top: number;
  left: number;
  above: boolean;
}

export function Popover({ id, anchor, open, title, children }: PopoverProps) {
  const [position, setPosition] = useState<Position | null>(null);

  useLayoutEffect(() => {
    if (!open || !anchor) return;
    const place = () => {
      const rect = anchor.getBoundingClientRect();
      const width = Math.min(WIDTH, window.innerWidth - 2 * MARGIN);
      const centre = rect.left + rect.width / 2 - width / 2;
      const left = Math.min(Math.max(centre, MARGIN), window.innerWidth - width - MARGIN);
      const above = rect.bottom + GAP + 180 > window.innerHeight && rect.top > 200;
      setPosition({ top: above ? rect.top - GAP : rect.bottom + GAP, left, above });
    };
    place();
    window.addEventListener("scroll", place, true);
    window.addEventListener("resize", place);
    return () => {
      window.removeEventListener("scroll", place, true);
      window.removeEventListener("resize", place);
    };
  }, [open, anchor]);

  if (!open || !position) return null;
  return createPortal(
    <div
      id={id}
      role="tooltip"
      className={styles.popover}
      style={{
        top: position.top,
        left: position.left,
        width: Math.min(WIDTH, window.innerWidth - 2 * MARGIN),
        transform: position.above ? "translateY(-100%)" : undefined,
      }}
    >
      {title && <p className={styles.title}>{title}</p>}
      <div className={styles.body}>{children}</div>
    </div>,
    document.body,
  );
}
