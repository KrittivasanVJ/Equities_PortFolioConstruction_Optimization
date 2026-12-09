/**
 * The sign-in page's background: candlesticks on made-up prices drifting slowly to the left,
 * with a 20-candle moving average. Quiet on purpose (thin strokes, low contrast, soft edges)
 * so the card on top stays the focus. A still picture for visitors who prefer reduced motion.
 */
import { useEffect, useRef } from "react";
import { candleStream, movingAverage, type Candle } from "../lib/candles";
import { useTheme } from "../lib/theme";
import styles from "./AuthPages.module.css";

const VISIBLE = 64; // candles across the screen
const AVERAGE = 20; // moving-average window
const SECONDS_PER_CANDLE = 2.2; // drift speed
const RANGE_EASING = 0.04; // how quickly the price scale follows the candles (per frame)

interface Colours {
  gain: string;
  loss: string;
  line: string;
  average: string;
  opacity: number;
}

function readColours(dark: boolean): Colours {
  const css = getComputedStyle(document.documentElement);
  const token = (name: string) => css.getPropertyValue(name).trim();
  return {
    gain: token("--color-gain-fill"),
    loss: token("--color-loss-fill"),
    line: token("--color-line"),
    average: token("--color-accent"),
    opacity: dark ? 0.5 : 0.36,
  };
}

export function CandlestickBackdrop() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const colours = useRef<Colours | null>(null);
  const [theme] = useTheme();

  // Colours follow the theme without restarting the animation.
  useEffect(() => {
    colours.current = readColours(theme === "dark");
  }, [theme]);

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext("2d");
    if (!element || !context) return;

    const next = candleStream(7374);
    const candles: Candle[] = Array.from({ length: VISIBLE + AVERAGE + 1 }, next);
    const range = { low: 0, high: 0 };
    [range.low, range.high] = priceRange(candles.slice(-VISIBLE));
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

    const resize = () => {
      const ratio = window.devicePixelRatio || 1;
      element.width = Math.round(element.clientWidth * ratio);
      element.height = Math.round(element.clientHeight * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
    };
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(element);

    let progress = 0; // how far the newest candle has formed, 0 … 1
    let previous = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      if (!still) {
        progress += (now - previous) / 1000 / SECONDS_PER_CANDLE;
        while (progress >= 1) {
          candles.shift();
          candles.push(next());
          progress -= 1;
        }
      }
      previous = now;
      const [low, high] = priceRange(candles.slice(-VISIBLE));
      range.low += (low - range.low) * RANGE_EASING;
      range.high += (high - range.high) * RANGE_EASING;
      if (colours.current) {
        draw(
          context,
          element.clientWidth,
          element.clientHeight,
          candles,
          progress,
          range,
          colours.current,
        );
      }
      if (!still) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, []);

  return <canvas ref={canvas} className={styles.backdrop} aria-hidden="true" />;
}

function priceRange(candles: Candle[]): [number, number] {
  return [Math.min(...candles.map((c) => c.low)), Math.max(...candles.map((c) => c.high))];
}

function draw(
  context: CanvasRenderingContext2D,
  width: number,
  height: number,
  candles: Candle[],
  progress: number,
  range: { low: number; high: number },
  colours: Colours,
) {
  context.clearRect(0, 0, width, height);
  const spacing = width / VISIBLE;
  const pad = (range.high - range.low) * 0.12;
  const y = (price: number) =>
    height - ((price - (range.low - pad)) / (range.high - range.low + 2 * pad)) * height;
  const x = (i: number) => (i - progress) * spacing; // i = position among the visible candles

  // Faint horizontal guides.
  context.globalAlpha = 0.7;
  context.strokeStyle = colours.line;
  context.lineWidth = 1;
  for (let g = 1; g < 5; g++) {
    const gy = Math.round((g * height) / 5) + 0.5;
    context.beginPath();
    context.moveTo(0, gy);
    context.lineTo(width, gy);
    context.stroke();
  }

  const visible = candles.slice(-VISIBLE - 1);
  const body = Math.max(2, spacing * 0.56);
  context.globalAlpha = colours.opacity;
  visible.forEach((candle, i) => {
    const forming = i === visible.length - 1; // the newest candle grows while it forms
    const share = forming ? progress : 1;
    const close = candle.open + (candle.close - candle.open) * share;
    const high =
      Math.max(candle.open, close) + (candle.high - Math.max(candle.open, candle.close)) * share;
    const low =
      Math.min(candle.open, close) - (Math.min(candle.open, candle.close) - candle.low) * share;
    const colour = close >= candle.open ? colours.gain : colours.loss;
    const cx = x(i);
    context.strokeStyle = colour;
    context.fillStyle = colour;
    context.beginPath();
    context.moveTo(Math.round(cx) + 0.5, y(high));
    context.lineTo(Math.round(cx) + 0.5, y(low));
    context.stroke();
    const top = y(Math.max(candle.open, close));
    context.fillRect(cx - body / 2, top, body, Math.max(1, y(Math.min(candle.open, close)) - top));
  });

  // The moving average, drawn through the visible candles' closes.
  const average = movingAverage(
    candles.map((c) => c.close),
    AVERAGE,
  ).slice(-visible.length);
  context.globalAlpha = Math.min(0.55, colours.opacity + 0.1);
  context.strokeStyle = colours.average;
  context.lineWidth = 1.5;
  context.beginPath();
  average.forEach((value, i) =>
    i ? context.lineTo(x(i), y(value)) : context.moveTo(x(i), y(value)),
  );
  context.stroke();
  context.globalAlpha = 1;
}
