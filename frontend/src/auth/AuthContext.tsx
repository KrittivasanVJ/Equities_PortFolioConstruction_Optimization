/**
 * Who is signed in.
 *
 * The session (token, expiry and user) is kept in localStorage so a page reload does not sign
 * the user out. On start-up a stored session is confirmed with the server before the
 * application opens; an expired or revoked session simply leads back to the sign-in page.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api, setAccessToken, setUnauthorizedHandler } from "../api/client";
import type { Session } from "../api/types";

const STORAGE_KEY = "equities.session";

type Status = "checking" | "signedIn" | "signedOut";

interface AuthContextValue {
  status: Status;
  session: Session | null;
  signIn: (email: string, password: string) => Promise<void>;
  openReviewLink: (token: string) => Promise<void>;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function readStoredSession(): Session | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const session = JSON.parse(raw) as Session;
    return new Date(session.expiresAt).getTime() > Date.now() ? session : null;
  } catch {
    return null; // storage unavailable (private mode) or unreadable
  }
}

function storeSession(session: Session | null): void {
  try {
    if (session) window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Without storage the session still works until the page is closed.
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>("checking");
  const [session, setSession] = useState<Session | null>(null);
  // Every sign-in, reviewer link and sign-out starts a new generation. An answer that arrives
  // for an older generation (e.g. a slow session check) is ignored, so the newest action wins.
  const generation = useRef(0);

  const apply = useCallback((next: Session | null) => {
    storeSession(next);
    setAccessToken(next?.accessToken ?? null);
    setSession(next);
    setStatus(next ? "signedIn" : "signedOut");
  }, []);

  const signOut = useCallback(() => {
    generation.current += 1;
    apply(null);
  }, [apply]);

  // Restore a stored session, confirming it with the server first.
  useEffect(() => {
    setUnauthorizedHandler(signOut);
    const stored = readStoredSession();
    if (!stored) {
      apply(null);
      return () => setUnauthorizedHandler(null);
    }
    const started = generation.current;
    setAccessToken(stored.accessToken);
    api
      .me()
      .then((user) => generation.current === started && apply({ ...stored, user }))
      .catch(() => generation.current === started && apply(null));
    return () => setUnauthorizedHandler(null);
  }, [apply, signOut]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      session,
      signIn: async (email, password) => {
        const current = ++generation.current;
        const next = await api.signIn(email, password);
        if (generation.current === current) apply(next);
      },
      openReviewLink: async (token) => {
        const current = ++generation.current;
        const next = await api.openReviewLink(token);
        if (generation.current === current) apply(next);
      },
      signOut,
    }),
    [status, session, apply, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>.");
  return context;
}
