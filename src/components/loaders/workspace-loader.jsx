const traces = [
  "M100 100 H200 V210 H326",
  "M80 180 H180 V230 H326",
  "M60 260 H150 V250 H326",
  "M100 350 H200 V270 H326",
  "M700 90 H560 V210 H474",
  "M740 160 H580 V230 H474",
  "M720 250 H590 V250 H474",
  "M680 340 H570 V270 H474",
];

const dots = [
  [100, 100],
  [80, 180],
  [60, 260],
  [100, 350],
  [700, 90],
  [740, 160],
  [720, 250],
  [680, 340],
];

const pinYs = [205, 225, 245, 265];
const pinXs = [322, 470];

const css = `
  .wsl-container {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #141414;
  }

  .wsl-loader {
    width: 100%;
    max-width: 800px;
    padding: 0 16px;
  }

  .wsl-loader svg {
    display: block;
    width: 100%;
    height: auto;
  }

  .wsl-trace-bg {
    stroke: #3d3d3d;
    stroke-width: 1.8;
    fill: none;
  }

  .wsl-trace-flow {
    stroke: #399fff;
    color: #399fff;
    stroke-width: 1.8;
    fill: none;
    stroke-dasharray: 40 400;
    stroke-dashoffset: 438;
    filter: drop-shadow(0 0 6px currentColor);
    animation: wsl-flow 3s cubic-bezier(0.5, 0, 0.9, 1) infinite;
  }

  @keyframes wsl-flow {
    to { stroke-dashoffset: 0; }
  }

  .wsl-chip-body {
    stroke: #5a5a5a;
    stroke-width: 3;
    filter: drop-shadow(0 0 6px rgba(57, 159, 255, 0.25));
  }

  .wsl-chip-text {
    font-family: Arial, sans-serif;
    font-size: 22px;
    font-weight: bold;
    letter-spacing: 1px;
  }

  .wsl-chip-pin {
    stroke: #444;
    stroke-width: 0.5;
  }

  .wsl-dot {
    fill: #6b6b6b;
  }

  @media (prefers-reduced-motion: reduce) {
    .wsl-trace-flow {
      animation: none;
      opacity: 0.4;
    }
  }
`;

export default function WorkSpaceLoader({ label = "Loading" }) {
  return (
    <div
      className="wsl-container"
      role="status"
      aria-live="polite"
      aria-label={label}
    >
      <style>{css}</style>

      <div className="wsl-loader">
        <svg
          viewBox="0 0 800 500"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="wsl-chip-gradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#454545" />
              <stop offset="100%" stopColor="#222222" />
            </linearGradient>

            <linearGradient id="wsl-text-gradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#eeeeee" />
              <stop offset="100%" stopColor="#888888" />
            </linearGradient>

            <linearGradient id="wsl-pin-gradient" x1="1" y1="0" x2="0" y2="0">
              <stop offset="0%" stopColor="#bbbbbb" />
              <stop offset="50%" stopColor="#888888" />
              <stop offset="100%" stopColor="#555555" />
            </linearGradient>
          </defs>

          <g>
            {traces.map((d) => (
              <g key={d}>
                <path d={d} className="wsl-trace-bg" />
                <path d={d} className="wsl-trace-flow" />
              </g>
            ))}
          </g>

          <rect
            x={330}
            y={190}
            width={140}
            height={100}
            rx={20}
            ry={20}
            fill="url(#wsl-chip-gradient)"
            className="wsl-chip-body"
          />

          {pinXs.map((x) => (
            <g key={x}>
              {pinYs.map((y) => (
                <rect
                  key={y}
                  x={x}
                  y={y}
                  width={8}
                  height={10}
                  rx={2}
                  fill="url(#wsl-pin-gradient)"
                  className="wsl-chip-pin"
                />
              ))}
            </g>
          ))}

          <text
            x={400}
            y={240}
            fill="url(#wsl-text-gradient)"
            textAnchor="middle"
            dominantBaseline="middle"
            className="wsl-chip-text"
          >
            {label}
          </text>

          {dots.map(([cx, cy]) => (
            <circle
              key={`${cx}-${cy}`}
              cx={cx}
              cy={cy}
              r={5}
              className="wsl-dot"
            />
          ))}
        </svg>
      </div>
    </div>
  );
}
