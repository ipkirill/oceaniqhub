export function formatValue(value: number, unit: string): string {
  if (unit === "bool") return value >= 1 ? "ON" : "OFF";
  if (unit === "SG") return value.toFixed(3);
  if (unit === "pH") return value.toFixed(2);
  if (unit === "ppt" || unit === "°C" || unit === "A") return value.toFixed(1);
  if (unit === "%" || unit === "W") return value.toFixed(0);
  if (unit === "µS/cm") return value.toFixed(0);
  return Number(value).toFixed(1);
}

export function Sparkline({ points }: { points: { value: number }[] }) {
  if (points.length < 2) return <svg className="spark" />;
  const values = points.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const w = 200;
  const h = 42;
  const d = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - ((v - min) / span) * (h - 6) - 3;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg className="spark" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
      <path d={d} />
    </svg>
  );
}

/** Live sensor history chart for dashboard spotlight (area + stroke). */
export function LiveChart({
  points,
  status = "ok",
}: {
  points: { value: number }[];
  status?: string;
}) {
  const w = 360;
  const h = 110;
  const padT = 8;
  const padB = 6;
  if (points.length < 2) {
    return (
      <svg className="live-chart" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
        <line className="live-chart-baseline" x1="0" y1={h / 2} x2={w} y2={h / 2} />
      </svg>
    );
  }
  const values = points.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const innerH = h - padT - padB;
  const coords = values.map((v, i) => {
    const x = (i / (values.length - 1)) * w;
    const y = padT + innerH - ((v - min) / span) * innerH;
    return { x, y };
  });
  const line = coords
    .map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`)
    .join(" ");
  const area = `${line} L${w},${h} L0,${h} Z`;
  const uid = `lc-${status}-${values.length}-${min.toFixed(2)}-${max.toFixed(2)}`.replace(
    /[^a-zA-Z0-9.-]/g,
    "",
  );
  return (
    <svg className={`live-chart status-${status}`} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
      <defs>
        <linearGradient id={uid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" className="live-chart-stop-top" />
          <stop offset="100%" className="live-chart-stop-bot" />
        </linearGradient>
      </defs>
      <path className="live-chart-area" d={area} fill={`url(#${uid})`} />
      <path className="live-chart-line" d={line} />
    </svg>
  );
}

/** Larger chemistry trend with date labels (no chart library). */
export function TrendChart({
  points,
  unit,
}: {
  points: { date: string; value: number }[];
  unit?: string;
}) {
  if (points.length === 0) {
    return <div className="trend-empty">—</div>;
  }
  const w = 320;
  const h = 96;
  const padL = 8;
  const padR = 8;
  const padT = 10;
  const padB = 22;
  const values = points.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;
  const coords = points.map((p, i) => {
    const x =
      points.length === 1
        ? padL + innerW / 2
        : padL + (i / (points.length - 1)) * innerW;
    const y = padT + innerH - ((p.value - min) / span) * innerH;
    return { x, y, ...p };
  });
  const d = coords
    .map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`)
    .join(" ");
  const first = points[0]?.date?.slice(5) ?? "";
  const last = points[points.length - 1]?.date?.slice(5) ?? "";
  return (
    <div className="trend-chart">
      <svg className="trend-svg" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
        <path className="trend-path" d={d} />
        {coords.map((c) => (
          <circle key={`${c.date}-${c.value}`} className="trend-dot" cx={c.x} cy={c.y} r={2.5} />
        ))}
      </svg>
      <div className="trend-axis">
        <span>{first}</span>
        <span>
          {min.toFixed(span < 2 ? 2 : 1)}–{max.toFixed(span < 2 ? 2 : 1)}
          {unit ? ` ${unit}` : ""}
        </span>
        <span>{last}</span>
      </div>
    </div>
  );
}
