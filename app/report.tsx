import { useState } from "react";
import { Share2, Check } from "lucide-react";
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
  const [focus, highlight] = useState<Note | null>(null);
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
            "UEyes model estimate of visual attention in the first three seconds.",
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
        {r.sites.map((site, k) => {
          const v = site.views[index],
            b = focus && v.notes.includes(focus) ? focus.box : null;
          return (
            <article className="panel result" key={k}>
              <div className="flex justify-between items-center gap-3">
                <div className="min-w-0">
                  <h2 className="truncate" title={site.url}>
                    {site.url}
                  </h2>
                  <small>
                    {v.industry} · {v.device}
                  </small>
                </div>
                <div className="text-right">
                  <strong>{v.score}%</strong>
                  <small className="block">Alignment</small>
                </div>
              </div>
              <div className={"capture " + v.device}>
                <img alt={site.url} src={"data:image/jpeg;base64," + v.image} />
                <motion.img
                  key={map}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: opacity / 100 }}
                  alt={names[map]}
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
                  onClick={() => highlight(n)}
                >
                  <b>{n.text}</b>
                  <span>
                    {n.action}. Estimated shortfall of {n.deficit} percentage
                    points in this region.
                  </span>
                </button>
              ))}
              {!v.notes.length && (
                <p>No shortfall found in the highest-priority regions.</p>
              )}
            </article>
          );
        })}
      </div>
      <p className="info">
        Alignment measures the overlap of two normalized attention
        distributions. Estimates are exploratory and do not measure actual
        visits or conversions.
      </p>
    </>
  );
}
