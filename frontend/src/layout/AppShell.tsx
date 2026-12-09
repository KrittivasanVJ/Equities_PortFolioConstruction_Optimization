/**
 * The frame of the signed-in application: a top bar, the step guide on the left and the
 * current page on the right. The guide can be docked to a narrow rail of step numbers and
 * brought back; the choice is remembered.
 */
import { useState } from "react";
import { createPortal } from "react-dom";
import { Outlet } from "react-router";
import { useAuth } from "../auth/AuthContext";
import { Button, ButtonLink } from "../components/Button";
import { ThemeToggle } from "../components/ThemeToggle";
import { useStoredFlag } from "../lib/useStoredFlag";
import styles from "./AppShell.module.css";
import { GuidelineWindow } from "./GuidelineWindow";
import { StepNav } from "./StepNav";

const ROLE_LABEL = { analyst: "Team", reviewer: "Reviewer", admin: "Admin" } as const;
const GUIDE_DOCKED_KEY = "equities.guideDocked";

export function AppShell() {
  const { session, signOut } = useAuth();
  const [guidelineOpen, setGuidelineOpen] = useState(false);
  const [docked, setDocked] = useStoredFlag(GUIDE_DOCKED_KEY, false);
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
            <ButtonLink
              to="/architecture"
              size="sm"
              variant="quiet"
              icon="diagram"
              className={styles.topLink}
              aria-label="Architecture"
            >
              Architecture
            </ButtonLink>
            <Button
              size="sm"
              variant="quiet"
              icon="check"
              className={styles.topLink}
              aria-label="Guideline"
              onClick={() => setGuidelineOpen(true)}
            >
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
      <div className={docked ? `${styles.body} ${styles.docked}` : styles.body}>
        <aside className={styles.sidebar}>
          <StepNav docked={docked} onToggle={() => setDocked(!docked)} />
        </aside>
        <main className={styles.main} id="main">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
