/**
 * The stock list editor: chips for the chosen tickers, a field to add more, and quick-add
 * buttons for well-known stocks. Input is checked as it is typed, so mistakes are caught
 * before the analysis runs.
 */
import { useState, type FormEvent } from "react";
import { Button } from "./Button";
import { Icon } from "./Icon";
import styles from "./TickerInput.module.css";

// Yahoo Finance symbols: letters, digits and . - ^ = (e.g. BRK-B). Mirrors the API's check.
const TICKER_PATTERN = /^[A-Z0-9.\-^=]{1,15}$/;

const QUICK_ADD = ["GOOGL", "AMZN", "META", "TSLA", "BRK-B", "V", "WMT", "COST", "CVX", "PFE"];

interface TickerInputProps {
  tickers: string[];
  onChange: (tickers: string[]) => void;
  maxTickers: number;
}

export function TickerInput({ tickers, onChange, maxTickers }: TickerInputProps) {
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const full = tickers.length >= maxTickers;

  const add = (raw: string) => {
    const symbols = raw
      .split(/[\s,;]+/)
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean);
    if (symbols.length === 0) return;
    const invalid = symbols.filter((s) => !TICKER_PATTERN.test(s));
    if (invalid.length) {
      setError(
        `“${invalid[0]}” is not a valid ticker. Use letters, digits, “.” or “-”, e.g. BRK-B.`,
      );
      return;
    }
    const fresh = symbols.filter((s) => !tickers.includes(s));
    if (fresh.length === 0) {
      setError(`${symbols.join(", ")} ${symbols.length === 1 ? "is" : "are"} already in the list.`);
      return;
    }
    const room = maxTickers - tickers.length;
    if (fresh.length > room) {
      setError(`At most ${maxTickers} stocks. Remove some before adding more.`);
      return;
    }
    onChange([...tickers, ...fresh]);
    setDraft("");
    setError(null);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    add(draft);
  };

  return (
    <div className={styles.wrapper}>
      <ul className={styles.chips} aria-label="Chosen stocks">
        {tickers.map((ticker) => (
          <li key={ticker} className={styles.chip}>
            <span>{ticker}</span>
            <button
              type="button"
              className={styles.remove}
              aria-label={`Remove ${ticker}`}
              onClick={() => onChange(tickers.filter((t) => t !== ticker))}
            >
              <Icon name="cross" size={14} />
            </button>
          </li>
        ))}
        {tickers.length === 0 && <li className={styles.empty}>No stocks yet. Add at least two.</li>}
      </ul>

      <form className={styles.form} onSubmit={submit}>
        <label htmlFor="ticker-field" className={styles.fieldLabel}>
          Add a ticker
        </label>
        <div className={styles.row}>
          <input
            id="ticker-field"
            className={styles.field}
            value={draft}
            placeholder="e.g. GOOGL, or several: AMZN META"
            autoComplete="off"
            spellCheck={false}
            disabled={full}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? "ticker-error" : undefined}
            onChange={(event) => {
              setDraft(event.target.value.toUpperCase());
              setError(null);
            }}
          />
          <Button type="submit" icon="plus" disabled={full || draft.trim() === ""}>
            Add
          </Button>
        </div>
        {error && (
          <p id="ticker-error" className={styles.error} role="alert">
            {error}
          </p>
        )}
      </form>

      <div className={styles.quick}>
        <span className={styles.quickLabel}>Quick add</span>
        {QUICK_ADD.filter((t) => !tickers.includes(t)).map((ticker) => (
          <button
            key={ticker}
            type="button"
            className={styles.quickButton}
            disabled={full}
            onClick={() => add(ticker)}
          >
            + {ticker}
          </button>
        ))}
      </div>
    </div>
  );
}
