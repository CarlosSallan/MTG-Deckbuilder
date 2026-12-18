import { formatDay, t } from "../settings";

export interface ChartPoint {
  date: string;
  value: number;
  note?: string; // extra line of the tooltip
}

const ONE_DAY = 24 * 3600 * 1000;
const MAX_POINTS = 15; // with more days the points are too close, they only show on hover

function getDayNumber(date: string) {
  return new Date(date).getTime() / ONE_DAY;
}

// The limits are whole numbers, and wide enough so a small change looks small
function getLimits(points: ChartPoint[]) {
  const values = points.map((point) => point.value);
  const lowest = Math.min(...values);
  const highest = Math.max(...values);
  const space = Math.max(highest * 0.05, (highest - lowest) * 0.1);
  const bottom = Math.max(0, Math.floor(lowest - space));
  let top = Math.ceil(highest + space);
  if (top === bottom) {
    top = bottom + 1;
  }
  return { bottom, top };
}

// Where each day goes, in % of the chart. The days without data leave a gap
function getPositions(points: ChartPoint[]) {
  const { bottom, top } = getLimits(points);
  const firstDay = getDayNumber(points[0].date);
  const totalDays = getDayNumber(points[points.length - 1].date) - firstDay + 1;
  const width = 100 / totalDays;
  const positions = points.map((point) => {
    const x = (getDayNumber(point.date) - firstDay + 0.5) * width;
    const height = ((point.value - bottom) / (top - bottom)) * 100;
    // Near the sides the tooltip would go out of the screen
    let side = "";
    if (x < 35) {
      side = "from-left";
    }
    if (x > 65) {
      side = "from-right";
    }
    return { ...point, x, height, side };
  });
  return { positions, width, totalDays, labels: [top, (top + bottom) / 2, bottom] };
}

interface Props {
  points: ChartPoint[];
  format: (value: number) => string;
}

// One value per day. Each day shows its value on hover or focus
export default function LineChart({ points, format }: Props) {
  if (points.length === 0) {
    return <p className="muted">{t("noChartData")}</p>;
  }
  const { positions, width, totalDays, labels } = getPositions(points);
  let daysClass = "chart-days";
  if (totalDays <= MAX_POINTS) {
    daysClass = "chart-days with-points";
  }

  return (
    <div className="line-chart">
      <div className="chart-labels" aria-hidden="true">
        {labels.map((value, i) => (
          <span key={i}>{format(value)}</span>
        ))}
      </div>
      <div className="chart-plot">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <polyline points={positions.map((point) => `${point.x},${100 - point.height}`).join(" ")} />
        </svg>
        <ol className={daysClass}>
          {positions.map((point) => (
            <li
              key={point.date}
              tabIndex={0}
              aria-label={`${formatDay(point.date)}: ${format(point.value)}`}
              style={{ left: `${point.x - width / 2}%`, width: `${width}%` }}
            >
              <span className="chart-point" style={{ bottom: `${point.height}%` }} />
              <span className={`tooltip ${point.side}`}>
                <strong>{format(point.value)}</strong> {formatDay(point.date)}
                {point.note && <br />}
                {point.note}
              </span>
            </li>
          ))}
        </ol>
      </div>
      <div className="chart-dates" aria-hidden="true">
        <span>{formatDay(positions[0].date)}</span>
        {positions.length > 1 && <span>{formatDay(positions[positions.length - 1].date)}</span>}
      </div>
    </div>
  );
}
