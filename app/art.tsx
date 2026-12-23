export function Wave() {
  return (
    <svg
      className="wave"
      aria-hidden="true"
      viewBox="0 0 420 184"
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <linearGradient id="ink">
          <stop stopColor="#8978ff" />
          <stop offset=".44" stopColor="#6bd9ff" />
          <stop offset=".8" stopColor="#55ffe2" />
          <stop offset="1" stopColor="#b4ffcb" />
        </linearGradient>
        <pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">
          <circle cx="8" cy="8" r=".75" fill="#7fafc7" opacity=".32" />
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
              strokeWidth=".9"
              opacity={0.27 + 0.65 * Math.cos(t * 4) ** 2}
            />
          );
        })}
      </g>
    </svg>
  );
}
