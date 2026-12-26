# AttentionMap AI

Analyze a public HTTPS page or compare two designs against the same brief. Select desktop, tablet and mobile viewports, inspect three overlay modes, then select a recommendation to highlight its region. The Next.js workspace talks to FastAPI on loopback. All inference runs on that host. No AI API keys are used.

## Run locally

Tested on Apple Silicon with Node 24, Python 3.12, curl and uv. Run from the repository root. Installation downloads dependencies, Chromium and the [MiniLM encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The encoder installer checks SHA-256 digests. Trained heads are in Git.

```sh
npm ci
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python api/setup_encoder.py
.venv/bin/python search/install.py
.venv/bin/playwright install chromium --only-shell
npm run build
.venv/bin/python run.py
```

Open [the workspace](http://127.0.0.1:3100). Stop with Ctrl+C. The launcher starts a local development PostgreSQL cluster in `data/db` on port 55432 unless DATABASE_URL is set. Keep the adjacent password file private. The installer verifies the pinned SearXNG source archive and installs its dependencies separately in `data/search-env`. The launcher starts search on 127.0.0.1 port 8888. Keep that port private. For hot reload, start `data/search-env/bin/python search/serve.py`, `node dev-db.mjs`, `.venv/bin/python -m uvicorn api.main:app --no-access-log` and `npm run dev` in separate terminals.

## Three-screen workflow

1. **Analyze Website** captures the full desktop page. Use Compare designs for a second URL. The local worker caches at most three drafts for 15 minutes so generating the report can reuse the first capture.
2. **Refine the brief** reviews editable suggestions extracted from metadata and page text. MiniLM ranks candidate descriptions, audience phrases and action labels. Inferred audiences are suggestions. Keep the defaults or edit the objective and devices. Only your own URL is required. Discovery runs automatically for the primary design.
3. **Generate Report** opens independently scrollable findings and previews. Select a map, toggle the original first-screen prediction or full-page blend, and use zoom and opacity controls. In comparisons both previews remain available while the A/B switch changes the findings. History and share links also support older reports, which require rerunning for new metrics.

## Website pages

Generate a fresh report for a single homepage you are authorized to analyze. On Screen 3, **Website page** lists eligible links from the rendered header, navigation, page body and XML sitemaps. It appears when discovery finds at least one allowed internal page. Comparison reports, existing snapshots and direct non-homepage analyses keep their original workflow.

Selecting a new page runs its own context extraction, attention maps, audit, recommendations and competitor research for the original device selection. The **Website intelligence** summary compares the strongest and weakest measured SEO scores and full-page alignment for the selected device. Ties are shown together. Unanalyzed pages and missing scores do not enter the comparison.

Each page has a share link. Anyone with a linked report can view the other pages and request a listed page. The API creates a small PostgreSQL navigation index at startup, tied to the homepage report's 30-day lifetime. Returning to a saved page reads its existing report. Start a new homepage report for a fresh crawl.

| Environment variable | Default | Range |
| --- | ---: | ---: |
| `ATTENTIONMAP_MAX_PAGES` including home | 12 | 1–30 |
| `ATTENTIONMAP_MAX_DEPTH` path segments | 3 | 1–8 |
| `ATTENTIONMAP_MAX_SITEMAPS` XML documents | 2 | 0–5 |

Set these before starting the API. Discovery considers up to 600 rendered anchors and 2,000 locations per sitemap. It never recursively follows child links. The submitted page is captured as before. Automatic discovery uses the final HTTPS hostname and checks robots.txt for AttentionMap. Missing rules (404/410) allow discovery. Other robots failures stop it. The selector excludes off-host pages, credentials, queries, nofollow links and common private paths. Internal page requests recheck permissions, respect crawl delays and request rates, decline redirects and use isolated browser contexts. Sites with long crawl delays, login walls or unsupported directives may be unavailable. Page assets and existing external competitor audits are separate from internal link discovery.

Run `.venv/bin/python tests/pages_browser.py` with the stack running to check live navigation on Python.org, three device previews, summary scores, reload and cached switching.

## Visual Hierarchy

Generate a new report and select **Visual Hierarchy** on Screen 3. The fourth mode uses the full page, even when opened from First impression. Hover or focus a box to see its evidence. Select a priority change or an element in the findings to center it at the current zoom. Device, page and comparison selections use their own analysis. Older snapshots keep the original three modes.

The score is a transparent design heuristic from 0 to 100. The existing UEyes CNN estimates visual attention, and local Sentence Transformers weight the business description, audience and objective at 20%, 20% and 60% before tag emphasis and normalization. Predictions are estimates under the assumption that each section is viewed. They do not measure human behavior, conversion or accessibility compliance.

Each applicable check is clamped to 0–1. Metric scores are rounded means multiplied by 100, with contextual weighting for content priority. The overall score is the rounded weighted mean of available metric scores. A dash means no applicable evidence, and its weight is excluded.

| Metric | Weight | Evidence and calculation |
| --- | ---: | --- |
| Typography | 15 | Paragraph font size divided by 16 CSS pixels. Heading size divided by 1.5 times the median paragraph size for H1 or 1.2 times for other headings. |
| Contrast | 15 | Computed sRGB relative luminance contrast divided by 4.5, or 3 for text at least 24px or bold at least 18.67px. Skip unresolved backgrounds, gradients and unsupported color formats. CSS estimates can miss overlapping layers. |
| CTA visibility | 15 | Shorter side of a button, submit control or button-like padded link divided by 36px on desktop or 44px on touch layouts. Contrast and predicted prominence are assessed separately. |
| Positioning | 10 | Fraction of each heading or action starting in the opening viewport that fits before the fold. |
| Whitespace | 10 | Shortest distance to another non-overlapping extracted box divided by 8px. |
| Visual clarity | 10 | OpenCV Canny edge density in a 24px outer band, at up to 720px analysis width. Scales linearly from full credit at 8% or less to zero at 22% or more. |
| Image prominence | 5 | Predicted attention mass in an image or video box divided by its fraction of page area. |
| Content priority | 20 | Predicted mass divided by desired mass inside each labeled box, averaged using its normalized contextual priority. Overlapping boxes are assessed individually. |

Each element shows its weakest check, with severe text contrast or CTA size failures taking precedence. Green meets all targets. Red means the weighted mean of applicable checks is below 50% or contrast or CTA size falls below half its target. Amber signals other shortfalls. Recommendations use that evidence and sort critical issues first, then business priority and severity. These thresholds are design defaults. Review the evidence before changing a design.

The existing capture samples up to 100 labeled elements per viewport band and can also include up to 100 unlabeled media boxes of at least 1,600 square pixels. Unlabeled media stay out of text inference. For large pages the review is capped at 160 elements, combining top priorities, structural elements and a spread across DOM order. The panel shows coverage. Analysis uses the existing bounded CPU worker, screenshot, DOM capture, cached embeddings and full-page attention grids. SSE marks the computation as it starts. Saved PostgreSQL reports retain the resulting scores, boxes and evidence for repeat visits.

## Live progress and performance

The UI posts JSON to `/api/inspect/stream`, `/api/analyze/stream` and `/api/report/{root}/pages/{index}/stream` and reads Server-Sent Events with fetch. The existing JSON endpoints remain available. Disable buffering for these paths on any reverse proxy. Each `tasks` event records real transitions. The segmented indicator counts tasks, not elapsed time. The first `views` event opens the report, later devices append in selection order, and `seo` updates on-page findings. A final `done` supplies the saved token and audits without retransmitting images. Only saved reports enter history. Interrupted streams can be retried from the form.

The worker preloads local models and shares a sandboxed Chromium process with up to three isolated contexts. It overlaps responsive capture and competitor checks while limiting attention inference to one device at a time. A draft reuses URL/device screenshots and evidence when editing the brief. Start a new analysis to refresh the page. Up to 4,096 text vectors are cached in memory by digest. Screenshots, DOM boxes and saliency windows keep their original dimensions and normalization.

A single before/after timing on this Mac using TimesJobs, all three devices and five verified competitor pages per run measured 18.69 → 12.64 seconds for inspection and 128.15 → 24.93 seconds for a saved report. Competitor inspection fell from 96.52 to 21.13 seconds. These are local API timings after startup, not guarantees. To time the browser path, run `LONG_URL=https://www.timesjobs.com/ .venv/bin/python tests/full_browser.py`. Search availability, page changes and network latency affect results.

## SEO and competitor evidence

- The score is a transparent on-page checklist out of 100. Expand Audit details for weights and observed checks. It covers rendered metadata, headings, indexing directives, language, mobile viewport, image alternatives, internal links, text depth, sentence length and title relevance. These heuristics do not measure backlinks, Core Web Vitals or actual search traffic. Ranking readiness is strong from 85, moderate from 65, otherwise needs work. A detected noindex directive overrides readiness.
- For a URL-only request, POST `{"url":"https://example.com"}` to `/api/analyze`. The API generates the brief and analyzes all three devices. The stored report includes search evidence under `sites[0].seo`.
- Local spaCy and KeyBERT with Sentence Transformers MiniLM identify business phrases after filtering contact blocks, navigation and promotional text. Explicit service areas take priority over destination mentions. The English-language rules include study abroad counselling and SEO agencies. SearXNG sends up to two public service, business type and location queries to DuckDuckGo, Bing and Yahoo. Internet access is required. Edited brief text stays local.
- The single worker spaces network requests by at least 1.5 seconds and keeps up to 64 successful searches in memory for 30 minutes or until UTC midnight. Each query has two attempts of up to 11 seconds, with exponential delays after failures. Rate limiting by the local endpoint stops the search immediately. Individual engine warnings and missing matches appear under Search details. With search offline the primary report remains available.
- Playwright checks up to nine distinct HTTPS domains two at a time (26 seconds per site, 108 seconds total). It samples rendered content at several scroll depths and embeds available icons as small PNGs. A letter replaces an unavailable icon. Relevance weights local cosine similarity at 65%, service overlap at 25% and location at 10%. Candidates need a similarity of 0.38, a core service match and two shared terms (one for short profiles). Scores are heuristic. The report shows up to five qualifying sites using the same SEO rubric as the primary page. Fewer can appear if evidence is insufficient.
- Content gaps are candidate terms absent from captured text. Check them for business fit. Competitor-based action items cite passing audit counts or gaps shared by at least two peers. Saved reports retain their original evidence. Run a new analysis to refresh discovery.
- Positions require an exact URL with one engine and one source position in SearXNG. Readiness appears otherwise. Rankings depend on the query, date and network location. Relevance order and SEO scores never determine search positions.

## Models and interpretation

- The visual CNN consumes a 48×48 grid of color, contrast, edges and position. Training uses pixelwise cross-entropy on normalized three-second maps from [UEyes, Jiang et al., CHI 2023](https://zenodo.org/records/8010312). The first 320 screenshot names in archive order were shuffled with seed 42 and split 80/20. This subset is not a representative industry benchmark.
- [Measured results](models/metrics.json) include mean Pearson correlation against held-out maps, the same metric for the mean training map, and mean distribution overlap. No live gaze data is collected.
- Frozen English MiniLM embeddings feed a logistic industry classifier trained on 32 authored phrases across eight categories. The eight held-out phrases are a sanity check only. Unknown industries and multilingual pages may be misclassified.
- Desired attention is a heuristic. Semantic relevance weights the objective at 60%, business and audience at 20% each, with additional emphasis for headings and controls. Gaussian regions are centered on visible elements. Gap is positive desired mass minus predicted mass, clipped at zero. Each overlay scales independently. Alignment equals 100 times the sum of pointwise minima of the two normalized distributions. Recommendations use element type, position and local shortfall. Overlapping regions can share mass.
- Chromium attempts to reject optional cookies, scrolls through lazy content, waits for fonts and image decoding, then captures a full-resolution CSS-pixel document. Up to 100 readable elements per viewport contribute to the page target. Very late resources, consent walls, virtualized lists, nested scrollers and bot protection can affect coverage. Inspect the screenshot before acting. Pages exceeding 32,000 px in height, 4,096 px in width, 40 megapixels or 40 screens fail explicitly.
- Each viewport is predicted independently at half-screen strides. A footer-anchored crop and normalized cosine blending cover the final partial band without stretching it. Full-page alignment compares the two normalized page maps. Section alignment renormalizes both within each viewport band. First impression compares only the unblended opening screen and its visible targets. These estimates assume visitors reach a section and do not predict scroll depth or conversion lift.
- Use the section buttons to jump through a map, zoom or adjust opacity, and click a recommendation to locate it. Existing reports retain their original viewport scope. Rerun an archived analysis for full-page results.

## Reproduce and test

Training is optional. Use a fresh data directory for a different subset. The downloader reads byte ranges of the published ZIP, uses a sparse file and verifies each extracted member by CRC. Avoid copying sparse files with tools that expand them. Stop the API before replacing checkpoints.

```sh
.venv/bin/python api/dataset.py 320
.venv/bin/python -m api.train
```

With the stack running, execute `.venv/bin/python -m pytest -q` and `.venv/bin/python tests/browser.py`. Run `.venv/bin/python tests/full_browser.py` for URL-only discovery, three-device scroll, zoom, map alignment and footer checks on Boost Brands, or set LONG_URL to another multi-screen public page. Set `LONG_URL=https://leapscholar.com/ MIN_COMPETITORS=3` for a live discovery check that requires three qualifying sites. Integration checks also use example.com and example.org and create reports in the configured database. Browser screenshots go to the ignored data directory. Use a test database.

## Private deployment

Run the build above under an unprivileged account with sandboxed Chromium, a dedicated PostgreSQL database and DATABASE_URL in the service environment. The database role needs table creation and read/write access. Use a process supervisor for `.venv/bin/python run.py`. The default web port is 3100, configurable with PORT. Keep port 8000 private. Check `/api/health` for readiness. Use one worker per installation to limit memory use. Busy analyses return HTTP 429.

For remote access, place the web port behind an authenticated TLS reverse proxy. Set a 420 second upstream timeout, request limits and rate limits. Keep report URLs out of access logs. Isolate capture from internal networks and host secrets with outbound firewall rules before allowing untrusted users. The application restricts Chromium to HTTPS via a public IPv4 CONNECT proxy and blocks service workers, popups and WebSockets. It has no built-in user accounts or tenant isolation.

Submit only non-sensitive public URLs. Reports include URLs, screenshots, objective and derived findings. Anyone with network access and the random link can read a report for 30 days. Expired rows are purged on the next successful analysis. Browser history stores up to 40 links. Loopback links work on this computer only.

### Netlify frontend

With Node 24 and the root npm dependencies installed, run `node build-netlify.mjs`. Deploy only the printed `out` directory to Netlify. Without a backend address this builds a UI preview with analysis offline. The regular local Next.js server still proxies requests to loopback.

For live analysis, provision the isolated backend described above first. Configure its authenticated HTTPS gateway for streaming POST responses, OPTIONS preflight and the existing request limits. Set `ATTENTIONMAP_FRONTEND_ORIGIN` on FastAPI to the exact HTTPS origin of the deployed site, without a trailing slash. This enables browser access for that origin only. Origin checks do not authenticate users. Keep the service private behind access controls. Set `NEXT_PUBLIC_API_ORIGIN` to the HTTPS gateway origin without a path or trailing slash when rebuilding the frontend, then redeploy. This value is public. Never put credentials in it. Verify capture, streaming updates and shared reports from the deployed origin before inviting users.

### Free cloud demo

The [Netlify app](https://attentionmap-ai.netlify.app/) connects directly to the Render API over HTTPS. Neon PostgreSQL stores reports. No local launcher is needed.

1. On Render, use a Free Docker web service with the repository root as build context, `deploy/render.Dockerfile`, one worker and health path `/health`. Set `ATTENTIONMAP_FRONTEND_ORIGIN=https://attentionmap-ai.netlify.app` and store the SSL-enabled Neon connection string as a private `DATABASE_URL` on Render only.
2. Deploy manually after backend updates. Check `/api/health` for database connectivity. The lightweight `/health` route lets the database sleep.
3. Build with `NEXT_PUBLIC_API_ORIGIN=https://attentionmap-ai-api.onrender.com node build-netlify.mjs`. Publish the printed output directory to the existing Netlify project. In a fresh browser, analyze a small public page, generate a report and reload its saved link.

The Docker image enables `ATTENTIONMAP_COMPACT=1`. It processes one job at a time, captures PNG strips and releases Chromium before running the trained CNN and MiniLM in separate short-lived float32 inference processes. Run `pytest tests/test_compact.py` with the local models installed to compare against the full runtime. Keep the exported saliency weights in sync with the training checkpoint.

Allow for cold starts and sequential device analysis. Large or script-heavy pages can exceed the 512 MB service limit. Search providers may decline automated requests. Use only public, non-sensitive data. The demo limits streaming POST requests to 12 starts per minute across the instance. The origin filter does not prevent direct API clients from consuming quotas. Monitor Render workspace hours, bandwidth, build minutes, Neon storage and compute, and Netlify credits. Use authenticated access and network isolation before wider production use.

### Optional private Mac demo (separate frontend build)

After local setup, double-click **Start Private Demo.command** in Finder. It starts missing services and opens [the private launcher](http://127.0.0.1:8310/) on this Mac. Keep the Mac awake and the launcher terminal open. If the browser requests local network access, allow it for attentionmap-ai.netlify.app. If your browser blocks loopback connections, use the [local workspace](http://127.0.0.1:3100/) instead. Press Ctrl+C in the launcher terminal to stop services it started. Existing services are reused and left running.

The launcher redirects to the Netlify frontend. Each bridge process generates a random key delivered in the URL fragment. The app removes the fragment and stores the key in that tab's session storage. Use the launcher again after restarting the bridge or opening a new tab. Only run this while you trust the deployed frontend. Do not share the launch redirect, browser session or keys. Anyone using the same Mac can open the launcher.

The bridge listens on loopback only and forwards authorized analysis streams and report reads to the local worker. There is no public tunnel. A report link alone cannot connect a remote viewer to this Mac. No new database or cloud compute subscription is required. This mode is active only in static builds without a configured HTTPS backend.
