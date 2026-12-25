import { ArrowUpRight, Check, Minus } from "lucide-react";
type CheckItem = {
  name: string;
  passed: boolean;
  weight: number;
  priority: string;
  advice: string;
};
type Note = { text: string; action: string; deficit: number; box: number[] };
export type Audit = {
  url: string;
  name: string;
  title: string;
  description: string;
  words: number;
  keywords: string[];
  matched: string[];
  headings: string[];
  checks: CheckItem[];
  score: number;
  readiness: string;
  location: string;
  peers?: Audit[];
  relevance?: number;
  favicon?: string;
  businessType?: string;
  checked?: number;
  gaps?: string[];
  provider?: string;
  queries?: string[];
  attempts?: number;
  services?: string[];
  warnings?: string[];
  engine?: string;
  rankQuery?: string;
  recommendations?: { priority: string; text: string }[];
  position?: number;
  query?: string;
  searched?: string;
  sourceAvailable?: boolean;
  failed?: string[];
};
function Rank({ a }: { a: Audit }) {
  return a.position ? (
    <span>
      #{a.position} · {a.engine || "DuckDuckGo"} results
      {a.rankQuery && <> for “{a.rankQuery}”</>}
    </span>
  ) : (
    <span>Ranking readiness · {a.readiness}</span>
  );
}
function Evidence({ a }: { a: Audit }) {
  return (
    <details>
      <summary>Audit details · {a.words} words</summary>
      <p>Title · {a.title || "Missing"}</p>
      <p>Description · {a.description || "Missing"}</p>
      <p>Headings · {a.headings.join(" / ") || "None"}</p>
      {a.checks.map((c) => (
        <div className="checkline" key={c.name}>
          {c.passed ? <Check /> : <Minus />}
          {c.name}
          <small>
            {c.passed ? c.weight : 0}/{c.weight}
          </small>
        </div>
      ))}
    </details>
  );
}
function Peer({ a, base }: { a: Audit; base: Audit }) {
  const delta = (positive: boolean) =>
    a.checks
      .filter(
        (c) =>
          c.passed === positive &&
          base.checks.some(
            (other) => other.name === c.name && other.passed !== positive,
          ),
      )
      .map((c) => c.name)
      .join(", ") || "No difference";
  return (
    <div className="peer">
      <a href={a.url} target="_blank" rel="noreferrer">
        {a.favicon?.startsWith("data:image/png;base64,") ? (
          <img width={32} height={32} src={a.favicon} alt="" />
        ) : (
          <span className="monogram">{a.name.slice(0, 1).toUpperCase()}</span>
        )}
        <span>
          <strong>{a.name}</strong>
          <small>{a.url}</small>
        </span>
        <ArrowUpRight size={16} />
      </a>
      <div className="peerMetrics">
        <span>
          SEO <strong>{a.score}/100</strong>
        </span>
        {a.relevance != null && (
          <span>
            Relevance <strong>{Math.round(100 * a.relevance)}%</strong>
          </span>
        )}
      </div>
      <p>Stronger on · {delta(true)}</p>
      <p>Content gaps · {a.gaps?.join(", ") || "None detected"}</p>
      <details>
        <summary>Comparison details</summary>
        <p>
          {a.location ? a.location + " · " : ""}
          <Rank a={a} />
        </p>
        <p>Shared keywords · {a.matched.join(", ") || "None"}</p>
        <p>Weaker on · {delta(false)}</p>
      </details>
      <Evidence a={a} />
    </div>
  );
}
export function Insights({
  children,
  seo: a,
  pending,
  url,
  score,
  first,
  peaks,
  map,
  choose,
  names,
  available,
  priority,
  notes,
  locate,
}: {
  children?: React.ReactNode;
  seo?: Audit;
  pending: boolean;
  url: string;
  score?: number | null;
  first: boolean;
  peaks?: string[];
  map: number;
  choose: (i: number) => void;
  names: string[];
  available: number;
  priority: string;
  notes: Note[];
  locate: (n: Note) => void;
}) {
  const fixes =
    a?.checks.filter((c) => !c.passed).sort((x, y) => y.weight - x.weight) ||
    [];
  return (
    <>
      <div className="scores">
        <div>
          SEO Score<strong>{a ? a.score + "/100" : "—"}</strong>
        </div>
        <div>
          Attention Alignment
          <strong>{score == null ? "—" : score + "%"}</strong>
        </div>
      </div>
      {a ? (
        <div className="blockinfo">
          <h2>SEO Ranking</h2>
          <Rank a={a} />
          {pending ? (
            <p>Checking search evidence…</p>
          ) : a.provider ? (
            <p>
              {a.provider} · {a.searched} UTC
              <br />
              {!a.sourceAvailable
                ? "No search evidence available."
                : !a.position
                  ? "No verified engine position for this URL."
                  : ""}
            </p>
          ) : a.query ? (
            <p>
              <a
                target="_blank"
                rel="noreferrer"
                href={
                  "https://duckduckgo.com/?q=" + encodeURIComponent(a.query)
                }
              >
                “{a.query}” ↗
              </a>{" "}
              · {a.searched} UTC
              <br />
              {!a.sourceAvailable
                ? "Search unavailable."
                : a.position
                  ? "Observed for this exact URL."
                  : "No exact URL position verified."}
            </p>
          ) : (
            <p>No live search position available.</p>
          )}
          <p>
            Page keywords ·{" "}
            {a.keywords.slice(0, 6).join(", ") || "Insufficient text"}
          </p>
          <Evidence a={a} />
        </div>
      ) : (
        <p>Archived analysis · rerun for SEO and competitor data.</p>
      )}
      <div className="blockinfo">
        <h2>{first ? "First impression" : "Full-page attention"}</h2>
        {names.map((n, i) => (
          <button
            key={i}
            className="maprow"
            disabled={i >= available}
            aria-pressed={i === map}
            onClick={() => choose(i)}
          >
            {n}
            <small>
              {peaks?.[i] ||
                [
                  "UEyes visual saliency estimate",
                  priority,
                  "Unmet contextual priority",
                ][i]}
            </small>
          </button>
        ))}
        <p>
          {first
            ? "Opening screen only."
            : "Page alignment compares normalized attention across the entire page."}
        </p>
      </div>
      {children}
      {a && (
        <div className="blockinfo">
          <h2>SEO Improvements</h2>
          {fixes.map((c) => (
            <p key={c.name}>
              <b className={c.priority}>{c.priority}</b> {c.advice}
            </p>
          ))}
          {!fixes.length && (
            <p>All on-page checks passed for {new URL(url).hostname}.</p>
          )}
        </div>
      )}
      <div className="blockinfo">
        <h2>Content Recommendations</h2>
        <p>Primary focus · {priority}</p>
        {notes.map((n, i) => (
          <button key={i} className="note" onClick={() => locate(n)}>
            <b>{n.text}</b>
            <span>
              {n.action}. Estimated shortfall of {n.deficit} percentage points.
            </span>
          </button>
        ))}
        {a?.peers
          ?.filter((p) => p.gaps?.length)
          .slice(0, 2)
          .map((p) => (
            <p key={p.url}>
              Consider covering “{p.gaps![0]}” if it helps visitors compare your
              offer with {p.name}.
            </p>
          ))}
      </div>
      <div className="blockinfo">
        <h2>Competitor Analysis</h2>
        {!pending && a?.provider && (
          <>
            <p>
              {a.peers?.length || 0} potential competitors
              {a.location && ` · ${a.location}`}
            </p>
            <details open={!a.peers?.length}>
              <summary>
                {a.provider} · Search details
                {a.warnings?.length ? " · Warnings" : ""}
              </summary>
              <p>
                {a.attempts} search requests · {a.checked || 0} pages inspected
              </p>
              {a.services?.length ? (
                <p>
                  {a.services.join(", ")} · {a.businessType}
                </p>
              ) : null}
              {a.queries?.map((q) => (
                <p key={q}>Query · “{q}”</p>
              ))}
              {a.warnings?.map((w) => (
                <p key={w} className="warning">
                  {w}
                </p>
              ))}
              {a.failed?.map((u) => (
                <p key={u}>Could not verify {u}.</p>
              ))}
              <p>
                Relevance combines semantic similarity, shared services and
                location. All pages use the same SEO checklist.
              </p>
            </details>
            {a.recommendations?.map((f) => (
              <p key={f.text}>
                <b className={f.priority}>{f.priority}</b> {f.text}
              </p>
            ))}
          </>
        )}
        {pending ? (
          <p>
            Competitor results will appear here as soon as verification
            finishes.
          </p>
        ) : a?.peers?.length ? (
          <>
            {a.peers.map((p) => (
              <Peer key={p.url} base={a} a={p} />
            ))}
          </>
        ) : (
          <p>No verified comparison pages available.</p>
        )}
      </div>
    </>
  );
}
