/**
 * The frame of the signed-in application: a top bar, the step guide on the left and the
 * current step on the right.
 */
import { Outlet } from "react-router";
import { useAuth } from "../auth/AuthContext";
import { Button } from "../components/Button";
import styles from "./AppShell.module.css";
import { StepNav } from "./StepNav";

const ROLE_LABEL = { analyst: "Team", reviewer: "Reviewer", admin: "Admin" } as const;

export function AppShell() {
  const { session, signOut } = useAuth();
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
