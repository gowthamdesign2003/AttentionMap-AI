import { motion } from "framer-motion";
import { useState } from "react";
import { createPortal } from "react-dom";

const labels = { good: "Optimized", improve: "Improve", critical: "Critical" };
export type Finding = {
  box: number[];
  text: string;
  tag: string;
  status: keyof typeof labels;
  issue: string;
  evidence: string;
  action: string | null;
  details: string[];
};
export type Hierarchy = {
  score: number;
  metrics: Record<string, number | null>;
  elements: Finding[];
  total: number;
};
type Props = {
  data: Hierarchy;
  select: (item: Finding) => void;
  selected?: number[];
};

export function HierarchyPanel({ data, select, selected }: Props) {
  const { score, elements, metrics } = data;
  const fixes = elements.filter((e) => e.action);
  const critical = elements.filter((e) => e.status === "critical").length;
  const lead = fixes[0];
  return (
    <section className="blockinfo hierarchy">
      <h2>Visual Hierarchy</h2>
      <div className="vhIntro">
        <div className="vhRing" aria-label={score + " out of 100"}>
          <svg viewBox="0 0 88 88" aria-hidden>
            <circle cx="44" cy="44" r="39" stroke="var(--lavender)" />
            <motion.circle
              cx="44"
              cy="44"
              r="39"
              stroke="var(--violet)"
              strokeLinecap="round"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: score / 100 }}
              transition={{ duration: 0.8 }}
            />
          </svg>
          <strong>{score}</strong>
          <small>/100</small>
        </div>
        <div>
          <b>
            {elements.length} of {data.total} elements reviewed
          </b>
          <p>
            {lead ? (
              <>
                Start with {lead.issue.toLowerCase()} for “{lead.text}”.
              </>
            ) : (
              "All reviewed elements meet the applicable checks."
            )}
          </p>
          <small>
            {critical} critical · {fixes.length - critical} to improve
          </small>
        </div>
      </div>
      <div className="vhMetrics">
        {Object.entries(metrics).map(([name, value]) => (
          <div key={name}>
            <span>{name}</span>
            <strong>{value ?? "—"}</strong>
          </div>
        ))}
      </div>
      <small>
        Full page · Predicted attention is a model estimate. Unavailable checks
        (—) are excluded.
      </small>
      {lead && (
        <>
          <h3>Priority changes</h3>
          {fixes.slice(0, 4).map((e, i) => (
            <button
              key={i}
              className="vhRow"
              data-status={e.status}
              aria-pressed={selected === e.box}
              onClick={() => select(e)}
            >
              <b>
                {e.status === "critical" ? "High" : "Medium"} · {e.issue}
              </b>
              <strong>{e.text}</strong>
              <span>{e.action}</span>
              <small>{e.evidence}</small>
            </button>
          ))}
        </>
      )}
      <details>
        <summary>Element analysis · {elements.length}</summary>
        <div className="vhList">
          {elements.map((e, i) => (
            <button
              key={i}
              className="vhRow"
              data-status={e.status}
              aria-pressed={selected === e.box}
              onClick={() => select(e)}
            >
              <b>
                {labels[e.status]} · {e.tag}
              </b>
              <strong>{e.text}</strong>
              <small>{e.details.join(" · ")}</small>
            </button>
          ))}
        </div>
      </details>
    </section>
  );
}

export function Boxes({
  data,
  select,
  selected,
  opacity,
}: Props & { opacity: number }) {
  const [tip, setTip] = useState<{
    item: Finding;
    x: number;
    y: number;
  } | null>(null);
  function show(item: Finding, x: number, y: number) {
    setTip({
      item,
      x: Math.max(8, Math.min(x, window.innerWidth - 264)),
      y: y > window.innerHeight - 190 ? y - 165 : y + 12,
    });
  }
  return (
    <div
      className="vhBoxes"
      onMouseLeave={() => setTip(null)}
      onKeyDown={(e) => {
        if (e.key === "Escape") setTip(null);
      }}
    >
      {data.elements.map((e, i) => {
        const [x, y, w, h] = e.box;
        const active = selected === e.box;
        return (
          <button
            key={i}
            data-status={e.status}
            aria-label={[e.text, labels[e.status], e.evidence, e.action].join(
              " ",
            )}
            aria-pressed={active}
            style={{
              left: x * 100 + "%",
              top: y * 100 + "%",
              width: w * 100 + "%",
              height: h * 100 + "%",
              opacity: active ? 1 : opacity / 100,
              zIndex: active ? 1001 : Math.round(1000 * (1 - Math.sqrt(w * h))),
            }}
            onPointerEnter={(event) => show(e, event.clientX, event.clientY)}
            onPointerLeave={() => setTip(null)}
            onFocus={(event) => {
              const r = event.currentTarget.getBoundingClientRect();
              show(e, r.left, r.bottom);
            }}
            onBlur={() => setTip(null)}
            onClick={() => select(e)}
          />
        );
      })}
      {tip &&
        createPortal(
          <div
            role="tooltip"
            className="vhTip"
            style={{ left: tip.x, top: tip.y }}
          >
            <strong>
              {labels[tip.item.status]} · {tip.item.text.slice(0, 38)}
            </strong>
            <div>{tip.item.evidence}</div>
            {tip.item.action || "All applicable checks passed."}
          </div>,
          document.body,
        )}
    </div>
  );
}
