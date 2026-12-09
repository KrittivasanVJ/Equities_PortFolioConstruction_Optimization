/**
 * What one "Build the portfolios" request does on the server, stage by stage:
 *   0 the request  ·  1 data  ·  2 estimates  ·  3 portfolios  ·  4 the response.
 * Before the first analysis it describes the request; afterwards it shows the real counts.
 */
import { useEffect, useRef } from "react";
import type { Inputs } from "../../analysis/AnalysisContext";
import type { Analysis } from "../../api/types";
import { integer, longDate } from "../../lib/format";
import styles from "./PipelineAnimation.module.css";

interface PipelineProps {
  result: Analysis | null;
  inputs: Inputs;
  phase: number;
}

const MODEL_NAME = { ff5: "Fama-French 5-factor" } as const;

export function PipelineAnimation({ result, inputs, phase }: PipelineProps) {
  const stages = describe(result, inputs);
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    list.current?.children[phase]?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [phase]);
  return (
    <ol ref={list} className={styles.pipeline}>
      {stages.map((stage, i) => (
        <li
          key={stage.title}
          className={i === phase ? styles.current : i < phase ? styles.done : styles.upcoming}
          aria-current={i === phase ? "step" : undefined}
        >
          <span className={styles.where}>{stage.where}</span>
          <span className={styles.title}>{stage.title}</span>
          <span className={styles.detail}>{stage.detail}</span>
        </li>
      ))}
    </ol>
  );
}

function describe(result: Analysis | null, inputs: Inputs) {
  const n = result ? result.sample.tickers.length : inputs.tickers.length;
  const k = result ? result.factors.names.length : 5;
  const lambdas = result ? result.meanVariance.points.length : 81;
  const checks = result ? allChecks(result) : null;
  return [
    {
      where: "Browser → API on AWS",
      title: "POST /api/analysis",
      detail: `${n} stocks · ${longDate(inputs.start)} to ${longDate(inputs.end)} · ${MODEL_NAME[inputs.factorModel]}`,
    },
    {
      where: "Postgres price cache · Yahoo Finance for what is missing",
      title: "1 · Data",
      detail: result
        ? `${integer(result.sample.days)} aligned trading days × ${n} stocks of daily returns`
        : "Adjusted closes become aligned daily returns",
    },
    {
      where: "portfolio_lib",
      title: "2 · Estimates",
      detail: `μ: ${n} numbers · Σ: ${n} × ${n} · B: ${k} × ${n} (one regression per stock)`,
    },
    {
      where: "portfolio_lib",
      title: "3 · Portfolios",
      detail:
        `1 GMVP · ${lambdas} Mean-Variance (one per λ) · ${k} Minimum-Norm (one per factor)` +
        (checks ? ` · ${checks.passed} of ${checks.total} checks passed` : ""),
    },
    {
      where: "API → browser",
      title: "4 · Response",
      detail: "One response holds every number in the app, so switching portfolio or λ is instant.",
    },
  ];
}

function allChecks(result: Analysis): { passed: number; total: number } {
  const lists = [
    result.gmvp.checks,
    result.equalWeight.checks,
    ...result.meanVariance.points.map((p) => p.checks),
    ...result.minNorm.map((p) => p.checks),
  ];
  const all = lists.flat();
  return { passed: all.filter((c) => c.passed).length, total: all.length };
}
