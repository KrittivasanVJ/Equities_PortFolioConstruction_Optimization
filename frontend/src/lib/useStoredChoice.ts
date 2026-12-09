/** One of a few values, remembered in localStorage; a stored value no longer offered is ignored. */
import { useState } from "react";

export function useStoredChoice<T extends string | number>(
  key: string,
  options: readonly T[],
  initial: T,
): [T, (value: T) => void] {
  const [value, setValue] = useState<T>(() => {
    try {
      const stored = window.localStorage.getItem(key);
      return options.find((option) => String(option) === stored) ?? initial;
    } catch {
      return initial;
    }
  });
  const update = (next: T) => {
    setValue(next);
    try {
      window.localStorage.setItem(key, String(next));
    } catch {
      // Not remembering is harmless.
    }
  };
  return [value, update];
}
