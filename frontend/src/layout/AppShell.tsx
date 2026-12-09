/**
 * The frame of the signed-in application: a top bar, the step guide on the left and the
 * current step on the right.
 */
import { useState } from "react";
import { createPortal } from "react-dom";
import { Outlet } from "react-router";
import { useAuth } from "../auth/AuthContext";
import { Button } from "../components/Button";
import { ThemeToggle } from "../components/ThemeToggle";
import styles from "./AppShell.module.css";
import { GuidelineWindow } from "./GuidelineWindow";
import { StepNav } from "./StepNav";

const ROLE_LABEL = { analyst: "Team", reviewer: "Reviewer", admin: "Admin" } as const;

export function AppShell() {
  const { session, signOut } = useAuth();
  const [guidelineOpen, setGuidelineOpen] = useState(false);
  return (
    <div className={styles.shell}>
      <header className={styles.topbar}>
        <div className={styles.brand}>
          <span className={styles.mark} aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          <div>
            <p className={styles.product}>Equities · Portfolio Construction</p>
            <p className={styles.course}>INFO 7374 Trading System Engineering</p>
          </div>
        </div>
        {session && (
          <div className={styles.user}>
            <Button size="sm" variant="quiet" icon="check" onClick={() => setGuidelineOpen(true)}>
              Guideline
            </Button>
            <ThemeToggle />
            <span className={styles.role}>{ROLE_LABEL[session.user.role]}</span>
            <span className={styles.name}>{session.user.name}</span>
            <Button
              size="sm"
              variant="secondary"
              icon="signOut"
              className={styles.signOut}
              aria-label="Sign out"
              onClick={signOut}
            >
              Sign out
            </Button>
          </div>
        )}
      </header>
      {guidelineOpen &&
        createPortal(<GuidelineWindow onClose={() => setGuidelineOpen(false)} />, document.body)}
      <div className={styles.body}>
        <aside className={styles.sidebar}>
          <StepNav />
        </aside>
        <main className={styles.main} id="main">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
