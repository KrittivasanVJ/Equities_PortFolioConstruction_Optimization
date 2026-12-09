/**
 * The components diagram: what runs where, and what each part is for.
 *
 * The drawing (positions, arrows) is in architecture/ComponentsDiagram.tsx; the words are here.
 */
import type { LaneId } from "./flows";

export type ComponentId =
  "web" | "netlify" | "caddy" | "fastapi" | "engine" | "factors" | "postgres" | "yahoo";

export interface ComponentInfo {
  name: string;
  /** Where it runs, e.g. "AWS EC2 · api container". */
  where: string;
  /** The small lines inside the component's box. */
  box: string[];
  description: string;
  facts: string[];
  /** Its columns in the detailed diagram. */
  lanes: LaneId[];
}

export const COMPONENTS: Record<ComponentId, ComponentInfo> = {
  web: {
    name: "Web app",
    where: "In the browser",
    box: ["React · TypeScript", "the six steps", "client.ts"],
    description:
      "What you are using now: a single-page app written in React and TypeScript and built with Vite into static files. It shows the six steps, the charts and the code windows, and keeps the analysis in the browser.",
    facts: [
      "AnalysisContext keeps the inputs, the result and the chosen portfolio; AuthContext keeps the session.",
      "client.ts is the only file that calls the API, and it adds the sign-in token to every request.",
      "Switching the portfolio, λ or the target factor uses the result already in the browser: no new request.",
    ],
    lanes: ["page", "state", "client"],
  },
  netlify: {
    name: "Netlify",
    where: "Static hosting",
    box: ["index.html", "JavaScript · CSS"],
    description:
      "Serves the built web app: one HTML file, its JavaScript and its CSS. No application code runs on Netlify; the browser downloads the files and runs them.",
    facts: [
      "Built with npm run build. VITE_API_URL, set at build time, tells the app where the API is.",
    ],
    lanes: [],
  },
  caddy: {
    name: "Caddy",
    where: "AWS EC2 · caddy container",
    box: ["HTTPS · port 443", "Let’s Encrypt"],
    description:
      "The only part of the server that is open to the internet. It holds the HTTPS certificate, which it obtains from Let’s Encrypt and renews by itself, and forwards every request to the API container.",
    facts: [
      "Listens on ports 80 and 443. The API container is not reachable from outside; only Caddy can talk to it, at api:8000.",
      "Compresses the answers and adds security headers (HSTS, nosniff).",
    ],
    lanes: [],
  },
  fastapi: {
    name: "FastAPI",
    where: "AWS EC2 · api container",
    box: ["Uvicorn · 2 workers", "/api/auth · /api/meta", "/api/analysis · /api/source"],
    description:
      "The API: Python 3.12 and FastAPI, run by Uvicorn with two worker processes. It checks the token on every protected request, validates the JSON, calls the engine and talks to the database.",
    facts: [
      "/api/auth: sign-in, reviewer links, and who is signed in. /api/meta: defaults and limits.",
      "/api/analysis: the analysis. /api/source: the code shown in the “Show the code” windows.",
      "Inputs that cannot give a meaningful answer are answered with 422 and a message the interface shows as it is.",
    ],
    lanes: ["router", "service"],
  },
  engine: {
    name: "Portfolio engine",
    where: "AWS EC2 · api container",
    box: ["portfolio_lib", "NumPy · pandas"],
    description:
      "The library that does the finance: returns, μ and Σ, the factor regressions, the three portfolios and their measures. The API calls it as ordinary Python functions, in the same process.",
    facts: [
      "Closed-form solutions with np.linalg.solve: Σ is never inverted.",
      "It reads and saves prices through a price store, which the API connects to PostgreSQL.",
    ],
    lanes: ["engine"],
  },
  factors: {
    name: "Fama-French file",
    where: "AWS EC2 · api container",
    box: ["FF5 daily CSV"],
    description:
      "The five Fama-French factors and the risk-free rate, daily, from Kenneth French’s data library. The file is copied into the API’s container image, so no request ever downloads it.",
    facts: [
      "Read once by each worker process, then kept in memory.",
      "It runs from July 1963 to the end of August 2026.",
    ],
    lanes: ["file"],
  },
  postgres: {
    name: "PostgreSQL",
    where: "AWS EC2 · db container",
    box: ["users · prices", "analysis_runs · audit_events"],
    description:
      "The database: PostgreSQL 16, in its own container. It keeps the accounts, every price downloaded so far, every analysis run and the audit trail.",
    facts: [
      "Saved prices protect the app from Yahoo Finance’s limits: a ticker is downloaded once, then read from here.",
      "Each request uses one database session, committed only when the request succeeds.",
    ],
    lanes: ["db"],
  },
  yahoo: {
    name: "Yahoo Finance",
    where: "Internet",
    box: ["missing prices only"],
    description:
      "Where the prices come from. The engine asks it, through the yfinance library, only for the tickers and dates the database does not have yet.",
    facts: [
      "Adjusted close prices: splits and dividends are already folded into the price.",
      "Invalid or delisted tickers come back empty and are reported to the user.",
    ],
    lanes: ["yahoo"],
  },
};

/** How the components are connected, for the diagram and for each component's details. */
export const CONNECTIONS: { from: ComponentId; to: ComponentId; label: string }[] = [
  { from: "netlify", to: "web", label: "app files" },
  { from: "web", to: "caddy", label: "HTTPS" },
  { from: "caddy", to: "fastapi", label: "proxy" },
  { from: "fastapi", to: "engine", label: "calls" },
  { from: "engine", to: "factors", label: "reads" },
  { from: "fastapi", to: "postgres", label: "SQL" },
  { from: "engine", to: "yahoo", label: "HTTPS" },
];
