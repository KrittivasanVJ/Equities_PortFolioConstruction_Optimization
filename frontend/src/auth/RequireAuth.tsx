import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { LoadingBar } from "../components/LoadingBar";
import { useAuth } from "./AuthContext";
import styles from "./RequireAuth.module.css";

/**
 * Shows its children only to a signed-in user; everyone else is sent to the sign-in page,
 * which returns them here afterwards. (The API checks the session on every request as well:
 * this guard is for the interface, the server is what enforces access.)
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "checking") {
    return (
      <div className={styles.checking}>
        <LoadingBar label="Checking your session…" />
      </div>
    );
  }
  if (status === "signedOut") {
    return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />;
  }
  return <>{children}</>;
}
