"use client";
import Link from "next/link";
import { apiFetch, connectDemo } from "./api";
import { useEffect, useState } from "react";
import { motion, MotionConfig } from "framer-motion";
import {
  History,
  ArrowRight,
  ArrowLeft,
  Globe2,
  LoaderCircle,
  Columns2,
  Focus,
  CircleHelp,
  CircleUserRound,
  X,
  Plus,
  Check,
  ExternalLink,
} from "lucide-react";
import { Results, type Report } from "./report";
import { Progress, DeviceIcon, stream, type Task } from "./progress";
import type { Audit } from "./insights";
import { Wave } from "./art";
type Entry = { token: string; title: string; date: string; created?: number };
type Brief = {
  business: string;
  audience: string;
  objectives: string[];
  draft: string;
  keywords: string[];
  location: string;
};
const sizes = ["Desktop", "Tablet", "Mobile"];
const address = (s: string) =>
  s.trim().includes("://") ? s.trim() : "https://" + s.trim();
export default function Home() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [url, setUrl] = useState(""),
    [second, compare] = useState(""),
    [dual, pair] = useState(false);
  const [brief, setBrief] = useState<Brief | null>(null),
    [goal, edit] = useState(""),
    [custom, write] = useState(false);
  const [devices, set] = useState(sizes);
  const [dialog, open] = useState(""),
    [busy, wait] = useState(false),
    [error, warn] = useState(""),
    [report, show] = useState<Report | null>(null),
    [history, save] = useState<Entry[]>([]);
  useEffect(() => {
    connectDemo();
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
      apiFetch("report/" + encodeURIComponent(token))
        .then(async (r) => {
          if (!r.ok) throw Error();
          show(await r.json());
        })
        .catch(() => warn("Report expired or unavailable."))
        .finally(() => wait(false));
    }
  }, []);

  function home() {
    show(null);
    setBrief(null);
    pair(false);
    setUrl("");
    compare("");
    set(sizes);
    warn("");
    open("");
    window.history.replaceState(null, "", "/");
    window.scrollTo(0, 0);
  }
  async function saved(token: string): Promise<Report> {
    const response = await apiFetch("report/" + token);
    if (!response.ok) throw Error("This saved page is no longer available.");
    return response.json();
  }
  async function receive(
    path: string,
    body: unknown,
    urls: string[],
    group?: Pick<Report, "root" | "pageIndex" | "navigation">,
  ): Promise<Report> {
    let sites: Report["sites"] = urls.map((url) => ({ url, views: [] }));
    let primary: Audit | undefined;
    let objective = goal;
    const final = await stream<
      Omit<Report, "sites"> & { audits: Audit[]; cached?: string }
    >(path, body, (msg) => {
      if (msg.event === "tasks") {
        setTasks(msg.data);
        return;
      }
      if (msg.event === "seo") {
        primary = msg.data;
      }
      if (msg.event === "views") {
        const { views, audits } = msg.data;
        objective = msg.data.objective;
        sites = sites.map((site, i) => ({
          ...site,
          views: [...site.views, views[i]],
          seo: audits?.[i] ?? site.seo,
        }));
        if (sites[0].views.length === 1) window.scrollTo(0, 0);
      }
      if (primary) sites = [{ ...sites[0], seo: primary }, ...sites.slice(1)];
      if (sites[0].views.length)
        show({ token: "", sites, objective, ...group });
    });
    if (final.cached) return saved(final.cached);
    return {
      ...final,
      sites: sites.map((site, i) => ({ ...site, seo: final.audits[i] })),
    };
  }
  async function choosePage(index: number) {
    if (busy || !report?.navigation || !report.root) return;
    const previous = report;
    const entry = report.navigation.pages[index];
    wait(true);
    setTasks([]);
    warn("");
    try {
      const next = entry.token
        ? await saved(entry.token)
        : await receive(
            "report/" + report.root + "/pages/" + index,
            {},
            [entry.url],
            {
              navigation: report.navigation,
              root: report.root,
              pageIndex: index,
            },
          );
      show(next);
      window.history.replaceState(null, "", "/?report=" + next.token);
      window.scrollTo(0, 0);
    } catch (err) {
      show(previous);
      warn(err instanceof Error ? err.message : "Page analysis failed.");
    } finally {
      wait(false);
      setTasks([]);
    }
  }
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const urls = dual ? [address(url), address(second)] : [address(url)];
    wait(true);
    setTasks([]);
    window.scrollTo(0, 0);
    warn("");
    try {
      if (!brief) {
        const suggestion = await stream<Brief>(
          "inspect",
          { url: urls[0] },
          (msg) => {
            if (msg.event === "tasks") setTasks(msg.data);
          },
        );
        setBrief(suggestion);
        edit(suggestion.objectives[0]);
        write(false);
        window.scrollTo(0, 0);
        return;
      }
      const result = await receive(
        "analyze",
        {
          urls,
          devices,
          business: brief.business,
          audience: brief.audience,
          objective: goal,
          draft: brief.draft,
        },
        urls,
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
    } catch (e) {
      show(null);
      warn(
        e instanceof Error && !(e instanceof SyntaxError)
          ? e.message
          : "The analysis server is unavailable. Please retry.",
      );
    } finally {
      wait(false);
    }
  }
  const screen = report ? "Report" : brief ? "Context" : "Website";
  return (
    <MotionConfig reducedMotion="user">
      <div className={"studio " + screen}>
        <div className="mast">
          <button className="brand" disabled={busy} onClick={home}>
            <span className="logo">
              <Focus />
            </span>
            AttentionMap <em>AI</em>
          </button>
          <div className="flex items-center gap-3">
            {report && (
              <button disabled={busy} onClick={home}>
                <Plus />
                New analysis
              </button>
            )}
            <button
              disabled={busy}
              aria-label="Report history"
              onClick={() => open("Report history")}
            >
              <History />
              <span>History</span>
            </button>
            <button
              disabled={busy}
              aria-label="How it works"
              onClick={() => open("How it works")}
            >
              <CircleHelp />
            </button>
            <Link
              className="user-info"
              href="/profile"
              aria-label="User Info"
              title="User Info"
              target={
                busy || brief || report || url || second ? "_blank" : undefined
              }
              rel="noopener"
            >
              <CircleUserRound aria-hidden="true" />
              <span>User Info</span>
            </Link>
          </div>
        </div>
        {dialog && (
          <div className="veil" onClick={() => open("")}>
            <div
              className="panel sheet"
              role="dialog"
              aria-modal="true"
              aria-label={dialog}
              onClick={(e) => e.stopPropagation()}
            >
              <button
                className="float-right"
                aria-label="Close"
                onClick={() => open("")}
              >
                <X />
              </button>
              <h2>{dialog}</h2>
              {dialog === "Report history" ? (
                history.length ? (
                  history.map((h) => (
                    <a
                      key={h.token}
                      className="entry"
                      href={"/?report=" + h.token}
                    >
                      {h.title}
                      <small>{h.date}</small>
                      <ExternalLink />
                    </a>
                  ))
                ) : (
                  <p>Reports you generate here will appear for 30 days.</p>
                )
              ) : (
                <Guide />
              )}
            </div>
          </div>
        )}
        <motion.div
          key={screen}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="screen"
        >
          {report ? (
            <Results
              key={report.pageIndex ?? 0}
              report={report}
              choosePage={choosePage}
              error={error}
              busy={busy}
              tasks={busy ? tasks : []}
              revise={
                brief && !busy && !report.pageIndex
                  ? () => {
                      show(null);
                      window.history.replaceState(null, "", "/");
                      window.scrollTo(0, 0);
                    }
                  : undefined
              }
            />
          ) : (
            <form onSubmit={submit} className="flow">
              {busy && tasks.length > 0 && (
                <div className="loading">
                  <Progress tasks={tasks} />
                </div>
              )}
              <fieldset disabled={busy} hidden={busy && tasks.length > 0}>
                {!brief ? (
                  <div className="intro">
                    <div className="kicker">
                      <i />
                      Visual attention & SEO
                    </div>
                    <h1>
                      See what <em>stands out.</em>
                    </h1>
                    <p>
                      Explore where attention lands and how your website
                      performs in search.
                    </p>
                    <div className="searchbox">
                      <Globe2 />
                      <input
                        name="url"
                        required
                        aria-label="Website URL"
                        value={url}
                        onChange={(e) => setUrl(e.target.value)}
                        maxLength={2048}
                        placeholder="Enter your website URL"
                        autoCapitalize="off"
                        spellCheck={false}
                      />
                      <button type="submit" className="primary">
                        {busy ? (
                          <>
                            <LoaderCircle className="animate-spin" />
                            Analyzing…
                          </>
                        ) : (
                          <>
                            Analyze Website
                            <ArrowRight />
                          </>
                        )}
                      </button>
                    </div>
                    {dual && (
                      <input
                        className="second"
                        required
                        name="url"
                        aria-label="Comparison URL"
                        placeholder="Second website URL"
                        value={second}
                        onChange={(e) => compare(e.target.value)}
                      />
                    )}
                    <button
                      type="button"
                      className="compare"
                      onClick={() => pair(!dual)}
                    >
                      <Columns2 />
                      {dual ? "Use one website" : "Compare designs"}
                    </button>
                    {busy && (
                      <p aria-live="polite">
                        Reading the full page and identifying its audience…
                      </p>
                    )}
                  </div>
                ) : (
                  <div className="context">
                    <button
                      type="button"
                      className="back"
                      onClick={() => {
                        setBrief(null);
                        warn("");
                      }}
                    >
                      <ArrowLeft />
                      Back
                    </button>
                    <h1>
                      Refine the <em>brief.</em>
                    </h1>
                    <p>
                      Review the suggestions from {url} before generating your
                      report.
                    </p>
                    <label>
                      Business Description
                      <textarea
                        name="business"
                        required
                        minLength={2}
                        maxLength={500}
                        value={brief.business}
                        onChange={(e) =>
                          setBrief({ ...brief, business: e.target.value })
                        }
                      />
                    </label>
                    <label>
                      Target Audience
                      <input
                        required
                        name="audience"
                        minLength={2}
                        maxLength={250}
                        value={brief.audience}
                        onChange={(e) =>
                          setBrief({ ...brief, audience: e.target.value })
                        }
                      />
                    </label>
                    <div className="field">Primary Objective</div>
                    <div className="chips">
                      {brief.objectives.map((o) => (
                        <button
                          type="button"
                          key={o}
                          aria-pressed={!custom && goal === o}
                          onClick={() => {
                            edit(o);
                            write(false);
                          }}
                        >
                          {o}
                        </button>
                      ))}
                      <button
                        type="button"
                        aria-pressed={custom}
                        onClick={() => {
                          write(true);
                          edit("");
                        }}
                      >
                        + Custom objective
                      </button>
                    </div>
                    {custom && (
                      <input
                        name="objective"
                        aria-label="Custom objective"
                        required
                        minLength={2}
                        maxLength={250}
                        value={goal}
                        onChange={(e) => edit(e.target.value)}
                        placeholder="What should a visitor do?"
                      />
                    )}
                    <div className="field">Screen sizes</div>
                    <div className="chips">
                      {sizes.map((d) => (
                        <button
                          type="button"
                          key={d}
                          aria-label={d}
                          title={d}
                          aria-pressed={devices.includes(d)}
                          onClick={() =>
                            set(
                              devices.includes(d)
                                ? devices.filter((x) => x !== d)
                                : [...devices, d],
                            )
                          }
                        >
                          {devices.includes(d) && <Check />}
                          <DeviceIcon device={d} />
                        </button>
                      ))}
                    </div>
                    <p className="discovery">
                      Competitor analysis runs automatically. Local SearXNG
                      sends public page terms and location to search engines.
                    </p>
                    <button
                      className="primary"
                      type="submit"
                      disabled={!devices.length || busy}
                    >
                      {busy ? (
                        <>
                          <LoaderCircle className="animate-spin" />
                          Generating report…
                        </>
                      ) : (
                        <>
                          Generate Report
                          <ArrowRight />
                        </>
                      )}
                    </button>
                    <small>
                      {busy
                        ? "Capturing selected screens and checking comparison pages. This can take several minutes."
                        : "Report links expire after 30 days. Anyone with the link can view the report."}
                    </small>
                  </div>
                )}
                {error && <p role="alert">{error}</p>}
              </fieldset>
            </form>
          )}
        </motion.div>
        {screen === "Website" && (
          <div className="horizon">
            <Wave />
          </div>
        )}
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
