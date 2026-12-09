/** Sign-in for team members. Reviewers arrive through their link instead (see ReviewPage). */
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Button } from "../components/Button";
import { Notice } from "../components/Notice";
import { ThemeToggle } from "../components/ThemeToggle";
import styles from "./AuthPages.module.css";
import { CandlestickBackdrop } from "./CandlestickBackdrop";

export function SignInPage() {
  const { status, signIn } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/step/1";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (status === "signedIn") return <Navigate to={from} replace />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
      navigate(from, { replace: true });
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Sign-in failed. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={styles.page}>
      <CandlestickBackdrop />
      <ThemeToggle className={styles.themeCorner} />
      <div className={styles.card}>
        <p className={styles.eyebrow}>INFO 7374 · Equities</p>
        <h1 className={styles.title}>Portfolio Construction</h1>
        <p className={styles.lead}>
          Build and compare the Minimum-Norm, Global Minimum-Variance and Mean-Variance portfolios
          of any set of stocks, step by step.
        </p>
        <form className={styles.form} onSubmit={submit}>
          <label className={styles.field}>
            <span>Username or email</span>
            <input
              type="text"
              autoComplete="username"
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label className={styles.field}>
            <span>Password</span>
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {error && <Notice level="critical">{error}</Notice>}
          <Button type="submit" variant="primary" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </Button>
        </form>
        <p className={styles.note}>
          Reviewers: open the personal link you received. No password is needed.
        </p>
      </div>
    </div>
  );
}
