/**
 * The interface's icons: one stroke weight, square line caps and mitred corners, so they
 * match the square visual language of the rest of the application.
 */
import type { SVGProps } from "react";

const PATHS = {
  check: "M4 10.5l4 4 8-9",
  cross: "M5 5l10 10M15 5L5 15",
  info: "M10 9v6M10 5.5v.01",
  warning: "M10 5v6M10 14.5v.01",
  plus: "M10 4v12M4 10h12",
  arrowLeft: "M16 10H4M9 5l-5 5 5 5",
  arrowRight: "M4 10h12M11 5l5 5-5 5",
  chart: "M4 16V9M10 16V4M16 16v-5",
  table: "M3 5h14M3 10h14M3 15h14",
  signOut: "M8 4H4v12h4M12 6l4 4-4 4M16 10H8",
  refresh: "M16 10a6 6 0 1 1-2-4.5M16 3v4h-4",
  code: "M7 5l-5 5 5 5M13 5l5 5-5 5",
  diagram: "M2 3h6v4H2zM12 13h6v4h-6zM5 7v8h7",
  play: "M6 4l10 6-10 6z",
  pause: "M7 4v12M13 4v12",
  moon: "M16 12.5A6.5 6.5 0 0 1 7.5 4 6.5 6.5 0 1 0 16 12.5z",
  sun: "M10 6.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7zM10 1.5v2.5M10 16v2.5M1.5 10H4M16 10h2.5M4 4l1.8 1.8M14.2 14.2L16 16M4 16l1.8-1.8M14.2 5.8L16 4",
} as const;

export type IconName = keyof typeof PATHS;

interface IconProps extends Omit<SVGProps<SVGSVGElement>, "name"> {
  name: IconName;
  size?: number;
}

export function Icon({ name, size = 18, ...rest }: IconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="square"
      strokeLinejoin="miter"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
