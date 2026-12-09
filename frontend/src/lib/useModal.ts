/**
 * Behaviour shared by the full-screen windows: focus moves inside on open, the page behind
 * stops scrolling, Esc closes, Tab cycles within the window, and extra keys can be handled.
 *
 * Keys are handled only while focus is inside this window, so a window opened on top of
 * another (a code window over the guideline) receives its own keys.
 */
import { useEffect, useRef, type RefObject } from "react";

export function useModal(
  container: RefObject<HTMLElement | null>,
  onClose: () => void,
  onKey?: (event: KeyboardEvent) => void,
): void {
  const handlers = useRef({ onClose, onKey });
  useEffect(() => {
    handlers.current = { onClose, onKey };
  });

  useEffect(() => {
    container.current?.focus();
    const scroll = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const listener = (event: KeyboardEvent) => {
      const element = container.current;
      if (!element || !element.contains(event.target as Node)) return;
      if (event.key === "Escape") handlers.current.onClose();
      else if (event.key === "Tab") keepFocusInside(event, element);
      else handlers.current.onKey?.(event);
    };
    document.addEventListener("keydown", listener);
    return () => {
      document.removeEventListener("keydown", listener);
      document.body.style.overflow = scroll;
    };
  }, [container]);
}

function keepFocusInside(event: KeyboardEvent, container: HTMLElement) {
  const focusable = container.querySelectorAll<HTMLElement>(
    "button:not(:disabled), a[href], input:not(:disabled)",
  );
  if (focusable.length === 0) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (
    event.shiftKey &&
    (document.activeElement === first || document.activeElement === container)
  ) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}
