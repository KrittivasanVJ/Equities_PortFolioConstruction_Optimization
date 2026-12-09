/** Step 3 — the data that went in: aligned daily returns from adjusted prices. */
import { useState } from "react";
import { createPortal } from "react-dom";
import { CodeButton } from "../code/CodeButton";
import { useResult } from "../analysis/AnalysisContext";
import { GrowthDetail } from "../charts/GrowthDetail";
import { AMOUNTS, AmountPicker, GrowthTiles, money, type Amount } from "../charts/GrowthTiles";
import { ChartCard } from "../components/ChartCard";
import { DataTable } from "../components/DataTable";
import { Formula, Frac } from "../components/Formula";
import { Term } from "../components/Help";
import { Notice } from "../components/Notice";
import { Panel } from "../components/Panel";
import { StatRow, StatTile } from "../components/StatTile";
import { dollars, integer, longDate, multiple, percent } from "../lib/format";
import { useStoredChoice } from "../lib/useStoredChoice";
import { StepFrame } from "../layout/StepFrame";
import styles from "./steps.module.css";
import { ReturnValue } from "../components/ReturnValue";

export function DataStep() {
  const result = useResult();
  const { sample, assets, growth } = result;
  const finalGrowth = (ticker: string) => growth.series[ticker][growth.series[ticker].length - 1];
  const [amount, setAmount] = useStoredChoice<Amount>("equities.growthAmount", AMOUNTS, 1);
  const [open, setOpen] = useState<string | null>(null);
  const invested = dollars(amount, false);

  const close = () => {
    const last = open;
    setOpen(null);
    // Back to the tile of the last stock shown, so the keyboard continues from there.
    requestAnimationFrame(() =>
      document.querySelector<HTMLElement>(`[data-ticker="${last}"]`)?.focus(),
    );
  };

  return (
    <StepFrame number={3}>
      <StatRow>
        <StatTile
          label="Stocks used"
          value={String(sample.tickers.length)}
          caption={sample.tickers.join(" · ")}
        />
        <StatTile
          label={<Term term="tradingDays">Trading days</Term>}
          value={integer(sample.days)}
          caption="daily returns per stock"
        />
        <StatTile label="First return" value={longDate(sample.start)} />
        <StatTile label="Last return" value={longDate(sample.end)} />
      </StatRow>

      {result.notices.map((notice) => (
        <Notice key={notice.code} level={notice.level === "warning" ? "warning" : "info"}>
          {notice.message}
        </Notice>
      ))}

      <ChartCard
        title={`Growth of ${invested} in each stock`}
        help="growthOfOne"
        subtitle="All tiles share one vertical scale, so a higher line means more growth. Hover over a line to read any day; select a tile to see it in full."
        toolbar={<AmountPicker value={amount} onChange={setAmount} />}
        chart={
          <GrowthTiles
            dates={growth.dates}
            series={growth.series}
            assets={assets}
            amount={amount}
            onOpen={setOpen}
          />
        }
        table={
          <DataTable
            caption={`Growth of ${invested}, return and volatility per stock`}
            rows={assets}
            rowKey={(a) => a.ticker}
            columns={[
              { key: "ticker", header: "Stock", render: (a) => a.ticker },
              {
                key: "growth",
                header: `${invested} became`,
                align: "right",
                render: (a) => money(finalGrowth(a.ticker) * amount, amount),
              },
              {
                key: "multiple",
                header: "Multiple",
                align: "right",
                render: (a) => multiple(finalGrowth(a.ticker)),
              },
              {
                key: "return",
                header: "Return a year",
                align: "right",
                render: (a) => <ReturnValue value={a.expectedReturn} />,
              },
              {
                key: "vol",
                header: "Volatility",
                align: "right",
                render: (a) => percent(a.volatility),
              },
              {
                key: "dd",
                header: "Max drawdown",
                align: "right",
                render: (a) => percent(-a.maxDrawdown),
              },
            ]}
          />
        }
      />
      {open &&
        createPortal(
          <GrowthDetail
            assets={assets}
            ticker={open}
            onTicker={setOpen}
            onClose={close}
            startDate={sample.preview.dates[0]}
            dates={growth.dates}
            series={growth.series}
            amount={amount}
            onAmount={setAmount}
          />,
          document.body,
        )}

      <Panel
        title="From prices to returns"
        help="dailyReturn"
        actions={<CodeButton topic="returns" />}
      >
        <Formula caption="Simple daily return of each stock, from adjusted close prices.">
          r<sub>t</sub> ={" "}
          <Frac
            num={
              <>
                P<sub>t</sub>
              </>
            }
            den={
              <>
                P<sub>t−1</sub>
              </>
            }
          />{" "}
          − 1
        </Formula>
        <p className={`${styles.prose} ${styles.afterFormula}`}>
          We use <Term term="adjustedClose">adjusted close prices</Term> so dividends and splits do
          not appear as jumps. μ and Σ use simple returns, because a portfolio's return is then
          exactly the weighted sum of its stocks' returns; the factor regressions use log returns
          ln(1 + r), as the professor specified. Days on which any stock has no price are removed,
          so all stocks are measured on the same {integer(sample.days)} days.
        </p>
      </Panel>
    </StepFrame>
  );
}
