"use client";
import { useEffect, useState } from "react";
import { motion, MotionConfig } from "framer-motion";
import {
  ScanLine,
  Columns2,
  History,
  CircleHelp,
  Monitor,
  Tablet,
  Smartphone,
  ArrowRight,
  Link2,
  SlidersHorizontal,
  Check,
  LoaderCircle,
  ShieldCheck,
  ChevronRight,
  Menu,
  X,
  Focus,
  Globe2,
  ExternalLink,
} from "lucide-react";
import { Results, type Report } from "./report";
import { Wave } from "./art";
const modes = [
  "New analysis",
  "Compare designs",
  "Report history",
  "How it works",
];
const icons = [ScanLine, Columns2, History, CircleHelp];
const screens = [
  ["Desktop", "1440 × 900"],
  ["Tablet", "820 × 1180"],
  ["Mobile", "390 × 844"],
];
const examples = ["Increase sign-ups", "Drive purchases", "Book more demos"];
type Entry = { token: string; title: string; date: string; created?: number };
export default function Home() {
  const [mode, change] = useState(0),
    [menu, toggle] = useState(false),
    [devices, set] = useState(["Desktop"]),
    [goal, edit] = useState(""),
    [busy, wait] = useState(false),
    [error, warn] = useState(""),
    [report, show] = useState<Report | null>(null),
    [history, save] = useState<Entry[]>([]);
  useEffect(() => {
    try {
      const entries: Entry[] = JSON.parse(
        localStorage.getItem("reports") || "[]",
      );
      const active = entries.filter(
        (e) => e.created && Date.now() - e.created < 30 * 86400000,
      );
      save(active);
      localStorage.setItem("reports", JSON.stringify(active));
    } catch {}
    const token = new URLSearchParams(location.search).get("report");
    if (token) {
      wait(true);
      fetch("/api/report/" + encodeURIComponent(token))
        .then(async (r) => {
          if (!r.ok) throw Error();
          show(await r.json());
        })
        .catch(() => warn("Report expired or unavailable."))
        .finally(() => wait(false));
    }
  }, []);
  function go(i: number) {
    change(i);
    toggle(false);
    show(null);
    warn("");
    window.history.replaceState(null, "", "/");
    window.scrollTo(0, 0);
  }
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const urls = data
      .getAll("url")
      .map((u) => String(u).trim())
      .map((u) => (u.includes("://") ? u : "https://" + u));
    wait(true);
    warn("");
    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          urls,
          devices,
          business: data.get("business"),
          audience: data.get("audience"),
          objective: goal,
        }),
      });
      const result = await res.json();
      if (!res.ok)
        throw Error(
          typeof result.detail === "string"
            ? result.detail
            : "Check your fields and use public HTTPS URLs.",
        );
      show(result);
      window.history.replaceState(null, "", "/?report=" + result.token);
      const entries = [
        {
          token: result.token,
          title: urls.map((u) => new URL(u).hostname).join(" vs "),
          date: new Date().toLocaleDateString(),
          created: Date.now(),
        },
        ...history,
      ].slice(0, 40);
      save(entries);
      try {
        localStorage.setItem("reports", JSON.stringify(entries));
      } catch {}
      window.scrollTo(0, 0);
    } catch (e) {
      warn(
        e instanceof Error && !(e instanceof SyntaxError)
          ? e.message
          : "Analysis server unavailable. Please retry.",
      );
    } finally {
      wait(false);
    }
  }
  const title = report ? "Report" : modes[mode];
  return (
    <MotionConfig reducedMotion="user">
      <div className="shell">
        {menu && (
          <button
            className="shade"
            aria-label="Close menu"
            onClick={() => toggle(false)}
          />
        )}
        <aside className={menu ? "open" : ""}>
          <div className="brand">
            <span className="logo">
              <Focus />
            </span>
            AttentionMap <em>AI</em>
            <button
              className="mobile"
              onClick={() => toggle(false)}
              aria-label="Close navigation"
            >
              <X />
            </button>
          </div>
          <nav>
            <small>Workspace</small>
            {modes.map((label, i) => {
              const Icon = icons[i];
              return (
                <button
                  key={label}
                  disabled={busy}
                  className={!report && mode === i ? "active" : ""}
                  onClick={() => go(i)}
                >
                  <Icon />
                  {label}
                </button>
              );
            })}
          </nav>
          <footer>
            <ShieldCheck />
            <div>
              Local inference<span>No external AI services</span>
            </div>
          </footer>
        </aside>
        <main>
          <header>
            <button
              className="mobile"
              aria-label="Open navigation"
              onClick={() => toggle(true)}
            >
              <Menu />
            </button>
            Workspace
            <ChevronRight />
            <b>{title}</b>
            <span className="badge">
              <i /> Local AI
            </span>
          </header>
          <motion.section
            key={title}
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
          >
            {report ? (
              <Results report={report} />
            ) : (
              <>
                <h1>{title}</h1>
                {mode < 2 ? (
                  <>
                    <p className="subtitle">
                      {mode
                        ? "Analyze two websites against the same audience and objective."
                        : "See what draws attention and how it aligns with your goals."}
                    </p>
                    <form onSubmit={submit}>
                      <fieldset disabled={busy} className="panel details">
                        <h2>
                          <Globe2 />
                          Website details
                        </h2>
                        {Array.from({ length: mode + 1 }, (_, i) => (
                          <label key={i}>
                            Website URL{mode ? " " + (i ? "B" : "A") : ""}
                            <div className="url">
                              <Link2 />
                              <input
                                name="url"
                                required
                                maxLength={2048}
                                placeholder={
                                  i
                                    ? "https://alternative.com"
                                    : "https://example.com"
                                }
                              />
                            </div>
                          </label>
                        ))}
                        <label>
                          Business description
                          <textarea
                            name="business"
                            required
                            minLength={2}
                            maxLength={500}
                            placeholder="What does your business do? What do you offer?"
                          />
                        </label>
                        <label>
                          Target audience
                          <input
                            name="audience"
                            required
                            minLength={2}
                            maxLength={250}
                            placeholder="e.g. Founders and product designers"
                          />
                        </label>
                        <label>
                          Primary objective
                          <input
                            name="objective"
                            required
                            minLength={2}
                            maxLength={250}
                            value={goal}
                            onChange={(e) => edit(e.target.value)}
                            placeholder="What should visitors do?"
                          />
                        </label>
                        <div className="chips">
                          {examples.map((x) => (
                            <button
                              key={x}
                              type="button"
                              aria-pressed={goal === x}
                              onClick={() => edit(x)}
                            >
                              {x}
                            </button>
                          ))}
                        </div>
                      </fieldset>
                      <div className="right">
                        <fieldset disabled={busy} className="panel options">
                          <Wave />
                          <h2>
                            <SlidersHorizontal />
                            Device selection
                          </h2>
                          <p>Choose one or more screen sizes.</p>
                          {screens.map(([device, dims], i) => {
                            const Icon = [Monitor, Tablet, Smartphone][i],
                              on = devices.includes(device);
                            return (
                              <button
                                type="button"
                                className="device"
                                key={device}
                                aria-pressed={on}
                                onClick={() =>
                                  set(
                                    on
                                      ? devices.filter((d) => d !== device)
                                      : [...devices, device],
                                  )
                                }
                              >
                                <Icon />
                                <span>
                                  {device}
                                  <small>{dims}</small>
                                </span>
                                <i>{on && <Check />}</i>
                              </button>
                            );
                          })}
                        </fieldset>
                        <button
                          type="submit"
                          className="primary"
                          disabled={!devices.length || busy}
                        >
                          {busy ? (
                            <>
                              <LoaderCircle className="animate-spin" />
                              Analyzing…
                            </>
                          ) : (
                            <>
                              {mode ? "Compare designs" : "Run analysis"}
                              <ArrowRight />
                            </>
                          )}
                        </button>
                        <small className="helper">
                          {busy
                            ? "Scrolling and analyzing the full page…"
                            : devices.length
                              ? "Public HTTPS only · Full page · Saved for 30 days"
                              : "Select at least one device"}
                        </small>
                      </div>
                    </form>
                  </>
                ) : mode === 2 ? (
                  <>
                    <p className="subtitle">
                      Reports created in this browser stay available for 30
                      days.
                    </p>
                    {history.length ? (
                      history.map((h) => (
                        <a
                          key={h.token}
                          className="panel entry"
                          href={"/?report=" + h.token}
                        >
                          {h.title}
                          <small>{h.date}</small>
                          <ExternalLink />
                        </a>
                      ))
                    ) : (
                      <div className="panel">
                        No analyses yet. Run an analysis to save your first
                        report.
                      </div>
                    )}
                  </>
                ) : (
                  <Guide />
                )}
              </>
            )}
            {error && <p role="alert">{error}</p>}
          </motion.section>
        </main>
      </div>
    </MotionConfig>
  );
}
function Guide() {
  return (
    <div className="guide panel">
      <h2>01 · Capture</h2>
      <p>
        Enter a public HTTPS page without sensitive information. Chromium
        scrolls through the page at each size and tries to reject optional
        cookies. Check the screenshot for remaining overlays.
      </p>
      <h2>02 · Map attention</h2>
      <p>
        A compact model trained on UEyes estimates attention in overlapping
        screens. Only the opening screen represents a first impression. Later
        estimates assume the visitor scrolls there. Local MiniLM embeddings rank
        visible elements against your brief. Desired attention is a design
        heuristic. The gap highlights unmet priorities.
      </p>
      <h2>03 · Review alignment</h2>
      <p>
        The score measures spatial overlap from 0 to 100%. Compare designs with
        the same brief and screen size. Select a recommendation to locate its
        region. Validate proposed changes with real users.
      </p>
      <h2>04 · Share carefully</h2>
      <p>
        Anyone with a report link can see its screenshots, URLs, objective and
        findings for 30 days. Local inference runs on the server hosting this
        workspace.
      </p>
    </div>
  );
}
