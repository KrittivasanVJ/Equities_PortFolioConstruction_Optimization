import type { ButtonHTMLAttributes, ReactNode } from "react";
import { NavLink, type NavLinkProps } from "react-router";
import styles from "./Button.module.css";
import { Icon, type IconName } from "./Icon";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** primary: the one main action on a screen · secondary: other actions · quiet: minor ones. */
  variant?: "primary" | "secondary" | "quiet";
  size?: "md" | "sm";
  icon?: IconName;
  iconAfter?: IconName;
  children: ReactNode;
}

export function Button({
  variant = "secondary",
  size = "md",
  icon,
  iconAfter,
  className,
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  const classes = [styles.button, styles[variant], styles[size], className].filter(Boolean);
  return (
    <button type={type} className={classes.join(" ")} {...rest}>
      {icon && <Icon name={icon} size={size === "sm" ? 16 : 18} />}
      <span>{children}</span>
      {iconAfter && <Icon name={iconAfter} size={size === "sm" ? 16 : 18} />}
    </button>
  );
}

interface ButtonLinkProps extends Omit<NavLinkProps, "className" | "children"> {
  variant?: "primary" | "secondary" | "quiet";
  size?: "md" | "sm";
  icon?: IconName;
  className?: string;
  children: ReactNode;
}

/** A link that looks like a button; marked as the current page while its page is open. */
export function ButtonLink({
  variant = "secondary",
  size = "md",
  icon,
  className,
  children,
  ...rest
}: ButtonLinkProps) {
  const classes = [styles.button, styles[variant], styles[size], className].filter(Boolean);
  return (
    <NavLink className={classes.join(" ")} {...rest}>
      {icon && <Icon name={icon} size={size === "sm" ? 16 : 18} />}
      <span>{children}</span>
    </NavLink>
  );
}
