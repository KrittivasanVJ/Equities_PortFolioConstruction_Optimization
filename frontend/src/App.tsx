/**
 * Routes.
 *
 *   /sign-in          team sign-in (public)
 *   /review#<token>   reviewer link for the professor and TA (public)
 *   /step/1 … /step/6 the guided workflow (signed-in users only)
 *   /architecture     how the application works: its components, every request and its code
 *
 * Steps 3–6 show results. Opened without one (after a reload, or from a bookmark), they rebuild
 * the analysis from the remembered inputs and stay where they are; only if that is impossible
 * do they send the user to step 2, where the reason is shown.
 */
import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { createBrowserRouter, Navigate, useParams } from "react-router";
import { AnalysisProvider, useAnalysis } from "./analysis/AnalysisContext";
import { RequireAuth } from "./auth/RequireAuth";
import { LoadingBar } from "./components/LoadingBar";
import { STEPS } from "./content/steps";
import { AppShell } from "./layout/AppShell";
import { ReviewPage } from "./pages/ReviewPage";
import { SignInPage } from "./pages/SignInPage";
import { CompareStep } from "./steps/CompareStep";
import { DataStep } from "./steps/DataStep";
import { EstimatesStep } from "./steps/EstimatesStep";
import { PeriodStep } from "./steps/PeriodStep";
import { PortfolioStep } from "./steps/PortfolioStep";
import { StocksStep } from "./steps/StocksStep";

// The Architecture page carries the code it shows, so it is loaded only when it is opened.
const ArchitecturePage = lazy(() =>
  import("./architecture/ArchitecturePage").then((module) => ({
    default: module.ArchitecturePage,
  })),
);

const STEP_PAGES: Record<number, () => ReactNode> = {
  1: StocksStep,
  2: PeriodStep,
  3: DataStep,
  4: EstimatesStep,
  5: PortfolioStep,
  6: CompareStep,
};

function StepPage() {
  const number = Number(useParams().step);
  const { meta, metaError, inputs, result, running, error, run } = useAnalysis();
  const step = STEPS[number - 1];
  const [rebuildStarted, setRebuildStarted] = useState(false);

  const missingResult = Boolean(step?.needsResult) && !result;
  const canRebuild = meta !== null && inputs.tickers.length >= meta.limits.minTickers;

  // A results step without results: rebuild once from the remembered inputs.
  useEffect(() => {
    if (missingResult && canRebuild && !running && !rebuildStarted) {
      setRebuildStarted(true);
      void run();
    }
  }, [missingResult, canRebuild, running, rebuildStarted, run]);

  if (!step) return <Navigate to="/step/1" replace />;
  if (missingResult) {
    const impossible = metaError !== null || (meta !== null && !canRebuild);
    const failed = rebuildStarted && !running && error !== null;
    if (impossible || failed) return <Navigate to="/step/2" replace />;
    return <LoadingBar label="Rebuilding the portfolios for your saved stocks and dates…" />;
  }
  const Page = STEP_PAGES[number];
  return <Page />;
}

function ProtectedApp() {
  return (
    <RequireAuth>
      <AnalysisProvider>
        <AppShell />
      </AnalysisProvider>
    </RequireAuth>
  );
}

export const router = createBrowserRouter([
  { path: "/sign-in", element: <SignInPage /> },
  { path: "/review", element: <ReviewPage /> },
  {
    path: "/",
    element: <ProtectedApp />,
    children: [
      { index: true, element: <Navigate to="/step/1" replace /> },
      { path: "step/:step", element: <StepPage /> },
      {
        path: "architecture",
        element: (
          <Suspense fallback={<LoadingBar label="Loading the architecture…" />}>
            <ArchitecturePage />
          </Suspense>
        ),
      },
    ],
  },
  { path: "*", element: <Navigate to="/" replace /> },
]);
