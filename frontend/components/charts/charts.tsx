'use client';

import type { ReactElement } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export const chartColors = {
  blue: '#3b82f6',
  violet: '#8b5cf6',
  cyan: '#22d3ee',
  pink: '#ec4899',
} as const;

const axisTick = { fill: '#94a3b8', fontSize: 11 };
const tooltipStyle = {
  background: '#0b1120',
  border: '1px solid #25325a',
  borderRadius: 8,
  fontSize: 12,
  color: '#e2e8f0',
};

export interface ChartSeries {
  key: string;
  label: string;
  color: string;
}

// Les interfaces TypeScript ne sont pas assignables à Record<string, …> : on accepte tout objet.
type Row = object;

function Frame({ children, height = 260 }: { children: ReactElement; height?: number }) {
  return (
    <div style={{ height }} className="w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );
}

export function AreaTrend({
  data,
  xKey,
  series,
  xFormatter,
  height,
}: {
  data: Row[];
  xKey: string;
  series: ChartSeries[];
  xFormatter?: (value: string) => string;
  height?: number;
}) {
  return (
    <Frame height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <defs>
          {series.map((s) => (
            <linearGradient key={s.key} id={`fill-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color} stopOpacity={0.35} />
              <stop offset="100%" stopColor={s.color} stopOpacity={0} />
            </linearGradient>
          ))}
        </defs>
        <CartesianGrid stroke="#192440" vertical={false} />
        <XAxis
          dataKey={xKey}
          tick={axisTick}
          tickLine={false}
          axisLine={false}
          minTickGap={24}
          tickFormatter={xFormatter}
        />
        <YAxis tick={axisTick} tickLine={false} axisLine={false} width={48} />
        <Tooltip contentStyle={tooltipStyle} labelFormatter={xFormatter} />
        {series.map((s) => (
          <Area
            key={s.key}
            type="monotone"
            dataKey={s.key}
            name={s.label}
            stroke={s.color}
            strokeWidth={2}
            fill={`url(#fill-${s.key})`}
          />
        ))}
      </AreaChart>
    </Frame>
  );
}

export function LineTrend({
  data,
  xKey,
  series,
  height,
}: {
  data: Row[];
  xKey: string;
  series: ChartSeries[];
  height?: number;
}) {
  return (
    <Frame height={height}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid stroke="#192440" vertical={false} />
        <XAxis dataKey={xKey} tick={axisTick} tickLine={false} axisLine={false} />
        <YAxis tick={axisTick} tickLine={false} axisLine={false} width={48} domain={[0, 100]} unit="%" />
        <Tooltip contentStyle={tooltipStyle} />
        <Legend wrapperStyle={{ fontSize: 12, color: '#94a3b8' }} />
        {series.map((s) => (
          <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={2} dot={false} />
        ))}
      </LineChart>
    </Frame>
  );
}

export function BarTrend({
  data,
  xKey,
  series,
  xFormatter,
  height,
}: {
  data: Row[];
  xKey: string;
  series: ChartSeries[];
  xFormatter?: (value: string) => string;
  height?: number;
}) {
  return (
    <Frame height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid stroke="#192440" vertical={false} />
        <XAxis
          dataKey={xKey}
          tick={axisTick}
          tickLine={false}
          axisLine={false}
          minTickGap={16}
          tickFormatter={xFormatter}
        />
        <YAxis tick={axisTick} tickLine={false} axisLine={false} width={48} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'rgba(59,130,246,0.08)' }} labelFormatter={xFormatter} />
        {series.map((s) => (
          <Bar key={s.key} dataKey={s.key} name={s.label} fill={s.color} radius={[4, 4, 0, 0]} />
        ))}
      </BarChart>
    </Frame>
  );
}

export function Donut({
  data,
  height = 240,
}: {
  data: { name: string; value: number; color: string }[];
  height?: number;
}) {
  return (
    <Frame height={height}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="85%" paddingAngle={3} stroke="none">
          {data.map((entry) => (
            <Cell key={entry.name} fill={entry.color} />
          ))}
        </Pie>
        <Tooltip contentStyle={tooltipStyle} />
        <Legend wrapperStyle={{ fontSize: 12, color: '#94a3b8' }} />
      </PieChart>
    </Frame>
  );
}
