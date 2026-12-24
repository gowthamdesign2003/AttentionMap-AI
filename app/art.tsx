export function Wave() {
  return (
    <svg
      className="wave"
      aria-hidden="true"
      viewBox="0 0 420 184"
      preserveAspectRatio="none"
    >
      <defs>
        <linearGradient id="ink">
          <stop stopColor="#8476ed" />
          <stop offset=".44" stopColor="#ceabff" />
          <stop offset=".8" stopColor="#9481ff" />
          <stop offset="1" stopColor="#f4b5da" />
        </linearGradient>
        <pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">
          <circle cx="8" cy="8" r=".75" fill="#7fafc7" opacity=".09" />
        </pattern>
      </defs>
      <rect width="420" height="184" fill="url(#dots)" />
      <g fill="none" stroke="url(#ink)">
        {Array.from({ length: 55 }, (_, i) => {
          const t = i / 54;
          return (
            <path
              key={i}
              d={`M -15 ${95 + 55 * t} C 70 ${-70 + 240 * t} 128 ${249 - 225 * t} 215 ${95 + 30 * t} S 318 ${-28 + 170 * t} 435 ${61 + 53 * t}`}
              strokeWidth=".34"
              opacity={0.27 + 0.65 * Math.cos(t * 4) ** 2}
            />
          );
        })}
      </g>
    </svg>
  );
}
