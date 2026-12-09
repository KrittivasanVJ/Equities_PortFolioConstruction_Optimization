/** Switches between the light and the dark theme. */
import { useTheme } from "../lib/theme";
import { Button } from "./Button";

export function ThemeToggle({ className }: { className?: string }) {
  const [theme, setTheme] = useTheme();
  const dark = theme === "dark";
  return (
    <Button
      size="sm"
      icon={dark ? "sun" : "moon"}
      className={className}
      aria-pressed={dark}
      onClick={() => setTheme(dark ? "light" : "dark")}
    >
      {dark ? "Light" : "Dark"}
    </Button>
  );
}
