import { useEffect, useRef, useState } from "react";
import { Share2, Check, Minus, Plus, Scan } from "lucide-react";
import { Progress, DeviceIcon, type Task } from "./progress";
import { motion } from "framer-motion";
import { SitePages, type Navigation } from "./site-pages";
import { Insights, type Audit } from "./insights";
import {
  Boxes,
  HierarchyPanel,
  type Hierarchy,
  type Finding,
} from "./hierarchy";
type Note = { text: string; action: string; deficit: number; box: number[] };
type View = {
  hierarchy?: Hierarchy | null;
  device: string;
  industry: string;
  image: string;
  score: number;
  priority: string;
  maps: string[];
  openingMaps?: string[];
  peaks?: string[];
  openingPeaks?: string[];
  notes: Note[];
  width?: number;
  height?: number;
  firstImpression?: number | null;
  sections?: { top: number; height: number; score: number | null }[];
};
export type Report = {
  root?: string;
  pageIndex?: number;
  navigation?: Navigation;
  token: string;
  objective: string;
  sites: { url: string; views: View[]; seo?: Audit }[];
};
export function Results({
  report: r,
  choosePage,
  busy,
  error,
  tasks,
  revise,
}: {
  report: Report;
  choosePage: (i: number) => void;
  busy: boolean;
  error: string;
  tasks: Task[];
  revise?: () => void;
}) {
  const [index, select] = useState(0),
    [map, setMap] = useState(0),
    [opacity, adjust] = useState(74),
    [opening, mode] = useState(false),
    [siteIndex, activate] = useState(0),
    [note, locate] = useState<{ box: number[] } | null>(null),
    [copied, copy] = useState(false);

  const names = ["Predicted attention", "Desired attention", "Attention gap"];
  const site = r.sites[siteIndex],
    v = site.views[index],
    first = opening && !!v.openingMaps;
  const maps = first ? v.openingMaps! : v.maps;
  const current = map === 3 && v.hierarchy ? 3 : maps[map] ? map : 0;
  function inspect(item: Finding, k = siteIndex) {
    activate(k);
    mode(false);
    setMap(3);
    locate({ box: item.box });
  }
  function changeMap(i: number) {
    if (i === 3) mode(false);
    locate(null);
    setMap(i);
  }
  return (
    <div className="split">
      {tasks.length > 0 && <Progress tasks={tasks} />}
      <div
        className="inspector"
        role="region"
        aria-label="Analysis findings"
        tabIndex={0}
      >
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <h1>
            {r.sites.length === 2 ? "Design comparison" : "Attention report"}
          </h1>
          <button
            disabled={!r.token || busy}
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
        {tasks.length > 0 && <Progress tasks={tasks} />}
        {r.navigation && (
          <SitePages
            navigation={r.navigation}
            index={r.pageIndex ?? 0}
            device={v.device}
            disabled={busy}
            choose={choosePage}
          />
        )}
        {error && <p role="alert">{error}</p>}
        <p className="subtitle">{r.objective}</p>
        {revise && (
          <button className="secondary" onClick={revise}>
            Edit brief
          </button>
        )}
        {r.sites.length > 1 && (
          <div className="tabs pair">
            {r.sites.map((item, i) => (
              <button
                key={i}
                aria-pressed={siteIndex === i}
                onClick={() => {
                  activate(i);
                  locate(null);
                }}
              >
                {i ? "B" : "A"} · {new URL(item.url).hostname}
              </button>
            ))}
          </div>
        )}
        <Insights
          pending={!r.token && siteIndex === 0}
          seo={site.seo}
          url={site.url}
          score={first ? v.firstImpression : v.score}
          first={first}
          peaks={first ? v.openingPeaks : v.peaks}
          map={current}
          choose={changeMap}
          names={names}
          available={maps.length}
          priority={v.priority}
          notes={v.notes}
          locate={(n) => {
            mode(false);
            if (map === 3) setMap(0);
            locate({ ...n });
          }}
        >
          {v.hierarchy && (
            <HierarchyPanel
              key={siteIndex + "-" + index}
              data={v.hierarchy}
              selected={note?.box}
              select={inspect}
            />
          )}
        </Insights>
        <small>
          Anyone with the link can view this report
          {r.navigation ? " and its linked pages" : ""} for 30 days. Scores are
          estimates and do not measure actual visits.
        </small>
      </div>
      <div className="preview">
        <div className="toolbar flex items-center justify-between gap-4 flex-wrap">
          <div className="tabs">
            {r.sites[0].views.map((v, i) => (
              <button
                key={i}
                aria-label={v.device}
                title={v.device}
                aria-pressed={index === i}
                onClick={() => {
                  select(i);
                  locate(null);
                }}
              >
                <DeviceIcon device={v.device} />
              </button>
            ))}
          </div>
          {v.openingMaps && (
            <div className="tabs">
              <button aria-pressed={!first} onClick={() => mode(false)}>
                Full page
              </button>
              <button
                aria-pressed={first}
                onClick={() => {
                  if (map === 3) setMap(0);
                  mode(true);
                  locate(null);
                }}
              >
                First impression
              </button>
            </div>
          )}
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
          {(v.hierarchy ? [...names, "Visual Hierarchy"] : names).map(
            (m, i) => (
              <button
                key={i}
                disabled={i !== 3 && !maps[i]}
                aria-pressed={current === i}
                onClick={() => changeMap(i)}
              >
                {m}
              </button>
            ),
          )}
        </div>
        <div className={r.sites.length === 2 ? "canvases twin" : "canvases"}>
          {r.sites.map((entry, k) => {
            const view = entry.views[index];
            const isFirst = first && !!view.openingMaps;
            const selected =
              isFirst && !view.openingMaps?.[current] ? 0 : current;
            return (
              <Workspace
                key={k + "-" + index + "-" + isFirst}
                url={entry.url}
                v={view}
                map={selected}
                inspect={(item) => inspect(item, k)}
                label={names[selected]}
                opacity={opacity}
                first={isFirst}
                note={siteIndex === k ? note : null}
              />
            );
          })}
        </div>
      </div>
    </div>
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
  first,
  note,
  inspect,
}: {
  url: string;
  v: View;
  map: number;
  label: string;
  opacity: number;
  first: boolean;
  note: { box: number[] } | null;
  inspect: (item: Finding) => void;
}) {
  const frame = useRef<HTMLDivElement>(null),
    canvas = useRef<HTMLDivElement>(null);
  const [zoom, scale] = useState(100),
    [active, select] = useState(0),
    [focus, highlight] = useState<{ box: number[] } | null>(null);
  const b = focus?.box;
  useEffect(() => {
    if (!note || first) {
      highlight(null);
      return;
    }
    highlight(note);
    jump(note.box[1] + note.box[3] / 2, note.box[0] + note.box[2] / 2, true);
    frame.current?.scrollIntoView({ block: "nearest" });
  }, [note, first]);
  const height = first ? v.sections?.[0].height : v.height;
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
      <div className="preview-title flex justify-between items-center gap-3">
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
          <strong>{percent(first ? v.firstImpression : v.score)}</strong>
          <small className="block">
            {first
              ? "Opening alignment"
              : v.sections
                ? "Page alignment"
                : "Alignment"}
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
      {!first && v.sections && (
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
          className={height && v.width ? "capture sized" : "capture"}
          ref={canvas}
          style={{
            width: zoom + "%",
            aspectRatio: v.width && height ? v.width + "/" + height : undefined,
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
          {map === 3 && v.hierarchy ? (
            <Boxes
              data={v.hierarchy}
              select={inspect}
              selected={b}
              opacity={opacity}
            />
          ) : (
            <motion.img
              key={map}
              initial={{ opacity: 0 }}
              animate={{ opacity: opacity / 100 }}
              alt={label}
              src={
                "data:image/png;base64," +
                (first ? v.openingMaps! : v.maps)[map]
              }
            />
          )}
          {b && map !== 3 && (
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
      <small>
        {map === 3 ? (
          <span className="vhLegend">
            <b data-status="good">Green · Optimized</b>
            <b data-status="improve">Amber · Improve</b>
            <b data-status="critical">Red · Critical</b> Hover or focus for
            evidence.
          </span>
        ) : (
          <>
            {first
              ? "Opening viewport only · unblended three-second prediction."
              : "Overlapping predictions assume each section is viewed. Section scores compare attention within that band."}{" "}
            Red marks higher intensity. A dash indicates no target signal.
          </>
        )}
      </small>
    </article>
  );
}
