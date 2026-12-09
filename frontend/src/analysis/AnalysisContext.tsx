/**
 * The state of the guided workflow, shared by all six steps.
 *
 *   inputs     the stocks, the period and the factor model (steps 1–2); remembered on reload
 *   result     the latest analysis from the API (steps 3–6); rebuilt automatically after a
 *              reload, from the remembered inputs (fast: the prices are cached on the server)
 *   stale      the inputs changed after the analysis ran, so the results no longer match them
 *   selection  which portfolio is shown: the method, the target factor and the risk aversion λ;
 *              remembered on reload
 *
 * One analysis contains every portfolio for every λ and every factor, so switching between
 * them is instant and never calls the server again.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { ApiError, api } from "../api/client";
import type { Analysis, FactorModelId, Meta, Method } from "../api/types";

const INPUTS_KEY = "equities.inputs";
const SELECTION_KEY = "equities.selection";

export interface Inputs {
  tickers: string[];
  start: string;
  end: string;
  factorModel: FactorModelId;
}

export interface Selection {
  method: Method;
  factorIndex: number;
  lambdaIndex: number;
}

interface AnalysisContextValue {
  meta: Meta | null;
  metaError: string | null;
  inputs: Inputs;
  updateInputs: (update: Partial<Inputs>) => void;
  resetInputs: () => void;
  result: Analysis | null;
  stale: boolean;
  running: boolean;
  error: string | null;
  /** Runs the analysis for the current inputs; resolves to true on success. */
  run: () => Promise<boolean>;
  selection: Selection;
  select: (update: Partial<Selection>) => void;
}

const AnalysisContext = createContext<AnalysisContextValue | null>(null);

function defaultInputs(meta: Meta): Inputs {
  return {
    tickers: meta.defaultTickers,
    start: meta.defaultStart,
    end: meta.defaultEnd,
    factorModel: meta.defaultFactorModel,
  };
}

/** A value remembered in localStorage, or null if there is none (or storage is unavailable). */
function readStored<T>(key: string, isValid: (value: unknown) => value is T): T | null {
  try {
    const raw = window.localStorage.getItem(key);
    const value: unknown = raw ? JSON.parse(raw) : null;
    return isValid(value) ? value : null;
  } catch {
    return null;
  }
}

function remember(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Not remembering is harmless: the user simply starts from the defaults next time.
  }
}

const isInputs = (value: unknown): value is Inputs =>
  typeof value === "object" && value !== null && Array.isArray((value as Inputs).tickers);

const isSelection = (value: unknown): value is Selection =>
  typeof value === "object" &&
  value !== null &&
  ["minNorm", "gmvp", "meanVariance"].includes((value as Selection).method) &&
  Number.isInteger((value as Selection).factorIndex) &&
  Number.isInteger((value as Selection).lambdaIndex);

// λ index −1 means "the server's default λ", applied when the first analysis arrives.
const DEFAULT_SELECTION: Selection = { method: "gmvp", factorIndex: 0, lambdaIndex: -1 };

function sameInputs(a: Inputs, b: Inputs): boolean {
  return (
    a.start === b.start &&
    a.end === b.end &&
    a.factorModel === b.factorModel &&
    a.tickers.length === b.tickers.length &&
    a.tickers.every((t, i) => t === b.tickers[i])
  );
}

const EMPTY_INPUTS: Inputs = { tickers: [], start: "", end: "", factorModel: "ff5" };

export function AnalysisProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [inputs, setInputs] = useState<Inputs>(
    () => readStored(INPUTS_KEY, isInputs) ?? EMPTY_INPUTS,
  );
  const [result, setResult] = useState<Analysis | null>(null);
  const [resultInputs, setResultInputs] = useState<Inputs | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selection, setSelection] = useState<Selection>(
    () => readStored(SELECTION_KEY, isSelection) ?? DEFAULT_SELECTION,
  );

  // Reference data (defaults, factor models, limits) comes from the server.
  useEffect(() => {
    api
      .meta()
      .then((loaded) => {
        setMeta(loaded);
        setInputs((current) => {
          if (!current.tickers.length) return defaultInputs(loaded);
          // A model the server no longer offers (FF3 was removed) falls back to the default.
          const offered = loaded.factorModels.some((m) => m.id === current.factorModel);
          return offered ? current : { ...current, factorModel: loaded.defaultFactorModel };
        });
      })
      .catch((reason: unknown) =>
        setMetaError(reason instanceof ApiError ? reason.message : "Could not load the settings."),
      );
  }, []);

  // Remember the inputs and the selection, so a reload or a later visit continues where it was.
  useEffect(() => remember(INPUTS_KEY, inputs), [inputs]);
  useEffect(() => remember(SELECTION_KEY, selection), [selection]);

  const updateInputs = useCallback((update: Partial<Inputs>) => {
    setInputs((current) => ({ ...current, ...update }));
  }, []);

  const resetInputs = useCallback(() => {
    if (meta) setInputs(defaultInputs(meta));
  }, [meta]);

  const run = useCallback(async () => {
    setRunning(true);
    setError(null);
    const requested = inputs;
    try {
      const analysis = await api.analyse(requested);
      setResult(analysis);
      setResultInputs(requested);
      // Keep the user's λ and factor when they still exist (the λ grid is the same every run).
      const points = analysis.meanVariance.points.length;
      setSelection((current) => ({
        ...current,
        lambdaIndex:
          current.lambdaIndex >= 0 && current.lambdaIndex < points
            ? current.lambdaIndex
            : analysis.meanVariance.defaultIndex,
        factorIndex: Math.min(Math.max(0, current.factorIndex), analysis.factors.names.length - 1),
      }));
      return true;
    } catch (reason) {
      setError(
        reason instanceof ApiError ? reason.message : "The analysis failed. Please try again.",
      );
      return false;
    } finally {
      setRunning(false);
    }
  }, [inputs]);

  const select = useCallback((update: Partial<Selection>) => {
    setSelection((current) => ({ ...current, ...update }));
  }, []);

  const value = useMemo<AnalysisContextValue>(
    () => ({
      meta,
      metaError,
      inputs,
      updateInputs,
      resetInputs,
      result,
      stale: result !== null && resultInputs !== null && !sameInputs(inputs, resultInputs),
      running,
      error,
      run,
      selection,
      select,
    }),
    [
      meta,
      metaError,
      inputs,
      updateInputs,
      resetInputs,
      result,
      resultInputs,
      running,
      error,
      run,
      selection,
      select,
    ],
  );

  return <AnalysisContext.Provider value={value}>{children}</AnalysisContext.Provider>;
}

export function useAnalysis(): AnalysisContextValue {
  const context = useContext(AnalysisContext);
  if (!context) throw new Error("useAnalysis must be used inside <AnalysisProvider>.");
  return context;
}

/** The result, for steps that are only reachable once an analysis exists. */
export function useResult(): Analysis {
  const { result } = useAnalysis();
  if (!result) throw new Error("This step needs an analysis; the router should have redirected.");
  return result;
}
