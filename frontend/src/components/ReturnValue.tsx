/**
 * A return, green for a gain and red for a loss. A value that rounds to zero stays neutral,
 * and a loss also carries its minus sign, so the colour is never the only cue.
 */
import { percent } from "../lib/format";

interface ReturnValueProps {
  value: number;
  format?: (value: number) => string;
}

export function ReturnValue({ value, format = percent }: ReturnValueProps) {
  const text = format(value);
  const visible = /[1-9]/.test(text); // e.g. "0.0%" is shown neutral
  const tone = !visible ? undefined : value > 0 ? "gain" : value < 0 ? "loss" : undefined;
  return <span className={tone}>{text}</span>;
}
