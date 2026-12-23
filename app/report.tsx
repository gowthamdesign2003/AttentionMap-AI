import { useRef, useState } from "react";
import { Share2, Check, Minus, Plus, Scan } from "lucide-react";
import { motion } from "framer-motion";
type Note = { text: string; action: string; deficit: number; box: number[] };
type View = {
  device: string;
  industry: string;
  image: string;
  score: number;
  priority: string;
  maps: string[];
  notes: Note[];
  width?: number;
  height?: number;
  firstImpression?: number | null;
  sections?: { top: number; height: number; score: number | null }[];
};
export type Report = {
  token: string;
  objective: string;
  sites: { url: string; views: View[] }[];
};
export function Results({ report: r }: { report: Report }) {
  const [index, select] = useState(0),
    [map, setMap] = useState(0),
    [opacity, adjust] = useState(74),
    [copied, copy] = useState(false);

  const names = ["Predicted attention", "Desired attention", "Attention gap"];
  return (
    <>
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <h1>
          {r.sites.length === 2 ? "Design comparison" : "Attention report"}
        </h1>
        <button
          className="secondary"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(location.href);
              copy(true);
              setTimeout(() => copy(false), 2200);
            } catch {
              prompt("Copy report URL", location.href);
            }
          }}
        >
          {copied ? <Check /> : <Share2 />}
          {copied ? "Link copied" : "Share report"}
        </button>
      </div>
      <p className="subtitle">
        {r.objective} · Anyone with the link can view this report for 30 days.
      </p>
      <div className="toolbar flex items-center justify-between gap-4 flex-wrap">
        <div className="tabs">
          {r.sites[0].views.map((v, i) => (
            <button
              key={i}
              aria-pressed={index === i}
              onClick={() => select(i)}
            >
              {v.device}
            </button>
          ))}
        </div>
        <label className="flex items-center gap-3">
          Overlay{" "}
          <input
            aria-label="Overlay opacity"
            type="range"
            value={opacity}
            onChange={(e) => adjust(+e.target.value)}
          />
          {opacity}%
        </label>
      </div>
      <div className="tabs maps">
        {names.map((m, i) => (
          <button key={i} aria-pressed={map === i} onClick={() => setMap(i)}>
            {m}
          </button>
        ))}
      </div>
      <p className="info">
        {
          [
            r.sites[0].views[index].sections
              ? "Each viewport is modeled independently, assuming it comes into view. The first impression uses only the opening screen."
              : "Archived first-viewport estimate for the first three seconds.",
            "Priority based on your brief, visible content and element roles.",
            "Areas where desired attention exceeds the model estimate.",
          ][map]
        }{" "}
        Red indicates higher intensity within each map.
      </p>
      <div
        className="grid gap-5"
        style={{
          gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,360px),1fr))",
        }}
      >
        {r.sites.map((site, k) => (
          <Workspace
            key={index + "-" + k}
            url={site.url}
            v={site.views[index]}
            map={map}
            label={names[map]}
            opacity={opacity}
          />
        ))}
      </div>
      <p className="info">
        Alignment measures the overlap of two normalized attention
        distributions. Page alignment uses the entire map. Section scores
        compare the distributions within each band. A dash means there is no
        local target signal. Estimates are exploratory and do not measure actual
        visits or conversions.
      </p>
    </>
  );
}

function percent(score?: number | null) {
  return score == null ? "—" : score + "%";
}
function Workspace({
  url,
  v,
  map,
  label,
  opacity,
}: {
  url: string;
  v: View;
  map: number;
  label: string;
  opacity: number;
}) {
  const frame = useRef<HTMLDivElement>(null),
    canvas = useRef<HTMLDivElement>(null);
  const [zoom, scale] = useState(100),
    [active, select] = useState(0),
    [focus, highlight] = useState<Note | null>(null);
  const b = focus?.box;
  function jump(y: number, x = 0, center = false) {
    const box = frame.current!,
      image = canvas.current!;
    box.scrollTo({
      top: y * image.clientHeight - (center ? box.clientHeight / 2 : 0),
      left: x * image.clientWidth - box.clientWidth / 2,
    });
  }
  function resize(value: number) {
    const box = frame.current!,
      image = canvas.current!;
    const y = box.scrollTop / image.clientHeight,
      x =
        (box.scrollLeft + box.clientWidth / 2 - image.offsetLeft) /
        image.clientWidth;
    scale(value);
    requestAnimationFrame(() => jump(y, x));
  }
  function update() {
    if (!v.sections || !v.height) return;
    const box = frame.current!,
      image = canvas.current!;
    const y =
      ((box.scrollTop +
        Math.min(box.clientHeight * 0.35, image.clientHeight * 0.05)) *
        v.height) /
      image.clientHeight;
    const last =
      box.scrollTop > 0 &&
      box.scrollHeight - box.clientHeight - box.scrollTop < 2;
    const i = last
      ? v.sections.length - 1
      : v.sections.findIndex((s) => s.top + s.height > y);
    if (i >= 0) select(i);
  }
  return (
    <article className="panel result">
      <div className="flex justify-between items-center gap-3">
        <div className="min-w-0">
          <h2 className="truncate" title={url}>
            {url}
          </h2>
          <small>
            {v.industry} · {v.device}
            {v.sections
              ? " · " + v.sections.length + " sections"
              : " · Archived viewport"}
          </small>
        </div>
        <div className="text-right shrink-0">
          <strong>{percent(v.score)}</strong>
          <small className="block">
            {v.sections ? "Page alignment" : "Alignment"}
          </small>
        </div>
      </div>
      <div className="canvas-tools">
        <small>
          First impression{" "}
          <b>{percent(v.sections ? v.firstImpression : v.score)}</b> · 3 s
        </small>
        <div className="magnify">
          <button
            aria-label="Zoom out"
            disabled={zoom <= 50}
            onClick={() => resize(zoom - 25)}
          >
            <Minus />
          </button>
          <span>{zoom}%</span>
          <button
            aria-label="Zoom in"
            disabled={zoom >= 300}
            onClick={() => resize(zoom + 25)}
          >
            <Plus />
          </button>
          <button
            aria-label="Reset zoom"
            title="Reset zoom"
            onClick={() => resize(100)}
          >
            <Scan />
          </button>
        </div>
      </div>
      {v.sections && (
        <div className="bands" aria-label="Section alignment">
          {v.sections.map((s, i) => (
            <button
              key={s.top}
              aria-pressed={active === i}
              title={s.top + "–" + (s.top + s.height) + " px"}
              onClick={() => {
                jump(s.top / v.height!);
                select(i);
              }}
            >
              Section {i + 1} <b>{percent(s.score)}</b>
            </button>
          ))}
        </div>
      )}
      <div
        className="viewer"
        tabIndex={0}
        role="region"
        aria-label={v.device + " attention map"}
        ref={frame}
        onScroll={update}
      >
        <div
          className="capture"
          ref={canvas}
          style={{
            width: zoom + "%",
            maxWidth:
              v.device === "Mobile"
                ? zoom * 3.9
                : v.device === "Tablet"
                  ? zoom * 8.2
                  : undefined,
          }}
        >
          <img
            width={v.width}
            height={v.height}
            alt={url}
            src={"data:image/jpeg;base64," + v.image}
          />
          <motion.img
            key={map}
            initial={{ opacity: 0 }}
            animate={{ opacity: opacity / 100 }}
            alt={label}
            src={"data:image/png;base64," + v.maps[map]}
          />
          {b && (
            <i
              style={{
                left: b[0] * 100 + "%",
                top: b[1] * 100 + "%",
                width: b[2] * 100 + "%",
                height: b[3] * 100 + "%",
              }}
            />
          )}
        </div>
      </div>
      <h2>Design priorities</h2>
      <p className="info">Highest contextual priority · {v.priority}</p>
      {v.notes.map((n, j) => (
        <button
          className="note"
          key={j}
          onMouseEnter={() => highlight(n)}
          onMouseLeave={() => highlight(null)}
          onFocus={() => highlight(n)}
          onBlur={() => highlight(null)}
          onClick={() => {
            highlight(n);
            jump(n.box[1] + n.box[3] / 2, n.box[0] + n.box[2] / 2, true);
            frame.current?.scrollIntoView({ block: "nearest" });
          }}
        >
          <b>{n.text}</b>
          <span>
            {n.action}. Estimated shortfall of {n.deficit} percentage points in
            this region.
          </span>
        </button>
      ))}
      {!v.notes.length && (
        <p>No shortfall found in the highest-priority regions.</p>
      )}
    </article>
  );
}
