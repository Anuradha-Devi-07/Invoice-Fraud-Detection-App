import { useId } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, XAxis, YAxis } from "recharts";

import { useTheme } from "../theme";

export interface BarDatum {
  key: string;
  label: string;
  value: number;
  color: string;
  /** Draw with diagonal stripes: tells apart two categories that share a colour family. */
  striped?: boolean;
}

/** Chart chrome per theme. Series colours come from the validated status palette. */
const CHROME = {
  light: { axis: "#64748b", grid: "#eef2f6", label: "#334155", stripeGap: "#ffffff" },
  dark: { axis: "#b4c0d2", grid: "#223047", label: "#f1f5f9", stripeGap: "#111a2b" },
};

/** Colours that get a brighter step on the dark surface. */
const DARK_SERIES: Record<string, string> = {
  "#2a78d6": "#3b8be6",
};

function useChartTheme() {
  const { dark } = useTheme();
  return {
    chrome: dark ? CHROME.dark : CHROME.light,
    color: (c: string) => (dark ? (DARK_SERIES[c] ?? c) : c),
  };
}

/** One stripe pattern per striped datum, coloured to match. Returned as raw <defs>,
 *  because Recharts only renders <defs> placed directly inside the chart. */
function stripeDefs(data: BarDatum[], prefix: string, color: (c: string) => string, gap: string) {
  return (
    <defs>
      {data
        .filter((d) => d.striped)
        .map((d) => (
          <pattern
            key={d.key}
            id={`${prefix}-${d.key}`}
            patternUnits="userSpaceOnUse"
            width="7"
            height="7"
            patternTransform="rotate(45)"
          >
            <rect width="7" height="7" fill={gap} />
            <rect width="4" height="7" fill={color(d.color)} />
          </pattern>
        ))}
    </defs>
  );
}

function cellProps(d: BarDatum, prefix: string, color: (c: string) => string) {
  return d.striped
    ? { fill: `url(#${prefix}-${d.key})`, stroke: color(d.color), strokeWidth: 1.5 }
    : { fill: color(d.color) };
}

/** Horizontal bars: category labels on the axis, value labelled at the bar end. */
export function HorizontalBars({ data, height }: { data: BarDatum[]; height?: number }) {
  const { chrome, color } = useChartTheme();
  const prefix = `stripe${useId().replace(/:/g, "")}`;
  const axis = { fontSize: 12, fill: chrome.axis };
  return (
    <ResponsiveContainer width="100%" height={height ?? Math.max(120, data.length * 40)}>
      <BarChart data={data} layout="vertical" margin={{ top: 0, right: 36, bottom: 0, left: 0 }} barCategoryGap={10}>
        {stripeDefs(data, prefix, color, chrome.stripeGap)}
        <CartesianGrid horizontal={false} stroke={chrome.grid} />
        <XAxis type="number" allowDecimals={false} tick={axis} axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="label" width={130} tick={axis} axisLine={false} tickLine={false} />
        <Bar dataKey="value" radius={[0, 4, 4, 0]} maxBarSize={18} isAnimationActive={false}>
          {data.map((d) => (
            <Cell key={d.key} {...cellProps(d, prefix, color)} />
          ))}
          <LabelList dataKey="value" position="right" stroke="none" style={{ fontSize: 12, fill: chrome.label, fontWeight: 600 }} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Vertical bars for a small ordered set of categories. */
export function ColumnBars({ data, height = 220 }: { data: BarDatum[]; height?: number }) {
  const { chrome, color } = useChartTheme();
  const prefix = `stripe${useId().replace(/:/g, "")}`;
  const axis = { fontSize: 12, fill: chrome.axis };
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 20, right: 8, bottom: 0, left: -20 }} barCategoryGap="30%">
        {stripeDefs(data, prefix, color, chrome.stripeGap)}
        <CartesianGrid vertical={false} stroke={chrome.grid} />
        <XAxis dataKey="label" tick={axis} axisLine={false} tickLine={false} />
        <YAxis allowDecimals={false} tick={axis} axisLine={false} tickLine={false} />
        <Bar dataKey="value" radius={[4, 4, 0, 0]} maxBarSize={56} isAnimationActive={false}>
          {data.map((d) => (
            <Cell key={d.key} {...cellProps(d, prefix, color)} />
          ))}
          <LabelList dataKey="value" position="top" stroke="none" style={{ fontSize: 12, fill: chrome.label, fontWeight: 600 }} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
