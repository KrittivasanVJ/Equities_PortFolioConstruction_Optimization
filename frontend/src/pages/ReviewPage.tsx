/**
 * The reviewer entrance: /review#<token>.
 *
 * The token travels after "#", which browsers never send to servers or write to logs. It is
 * exchanged once for a reviewer session, removed from the address bar, and the reviewer lands
 * on step 1 with the default stocks loaded.
 */
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { LoadingBar } from "../components/LoadingBar";
import { Notice } from "../components/Notice";
import { ThemeToggle } from "../components/ThemeToggle";
import styles from "./AuthPages.module.css";
import { CandlestickBackdrop } from "./CandlestickBackdrop";

export function ReviewPage() {
  const { openReviewLink } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return; // React may run effects twice in development
    started.current = true;
    const token = window.location.hash.replace(/^#/, "");
    window.history.replaceState(null, "", window.location.pathname); // drop the token from the URL
    if (!token) {
      setError("This link is incomplete. Please open the full link you received.");
      return;
    }
    openReviewLink(token)
      .then(() => navigate("/step/1", { replace: true }))
      .catch((reason: unknown) =>
        setError(reason instanceof ApiError ? reason.message : "This link could not be opened."),
      );
  }, [openReviewLink, navigate]);

  return (
    <div className={styles.page}>
      <CandlestickBackdrop />
      <ThemeToggle className={styles.themeCorner} />
      <div className={styles.card}>
        <p className={styles.eyebrow}>Reviewer access</p>
        <h1 className={styles.title}>Portfolio Construction</h1>
        {error ? (
          <>
            <Notice level="critical" title="The link did not work">
              {error}
            </Notice>
            <p className={styles.note}>
              Ask the team for a new link, or <Link to="/sign-in">sign in</Link> with an account.
            </p>
          </>
        ) : (
          <LoadingBar label="Opening your reviewer session…" />
        )}
      </div>
    </div>
  );
}
