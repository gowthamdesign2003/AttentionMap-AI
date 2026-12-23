# AttentionMap AI

Analyze a public HTTPS page or compare two designs against the same brief. Select desktop, tablet and mobile viewports, inspect three overlay modes, then select a recommendation to highlight its region. The Next.js workspace talks to FastAPI on loopback. All inference runs on that host. No AI API keys are used.

## Run locally

Tested on Apple Silicon with Node 24, Python 3.12, curl and uv. Run from the repository root. Installation downloads dependencies, Chromium and the [MiniLM encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The encoder installer checks SHA-256 digests. Trained heads are in Git.

```sh
npm ci
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python api/setup_encoder.py
.venv/bin/playwright install chromium --only-shell
npm run build
.venv/bin/python run.py
```

Open [the workspace](http://127.0.0.1:3100). Stop with Ctrl+C. The launcher starts a local development PostgreSQL cluster in `data/db` on port 55432 unless DATABASE_URL is set. Keep the adjacent password file private. For hot reload, start `node dev-db.mjs`, `.venv/bin/python -m uvicorn api.main:app --no-access-log` and `npm run dev` in separate terminals.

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

With the stack running, execute `.venv/bin/python -m pytest -q` and `.venv/bin/python tests/browser.py`. Run `.venv/bin/python tests/full_browser.py` for three-device scroll, zoom, map alignment and footer checks on Boost Brands, or set LONG_URL to another multi-screen public page. Integration checks also use example.com and example.org and create reports in the configured database. Browser screenshots go to the ignored data directory. Use a test database.

## Private deployment

Run the build above under an unprivileged account with sandboxed Chromium, a dedicated PostgreSQL database and DATABASE_URL in the service environment. The database role needs table creation and read/write access. Use a process supervisor for `.venv/bin/python run.py`. The default web port is 3100, configurable with PORT. Keep port 8000 private. Check `/api/health` for readiness. Use one worker per installation to limit memory use. Busy analyses return HTTP 429.

For remote access, place the web port behind an authenticated TLS reverse proxy. Set a 420 second upstream timeout, request limits and rate limits. Keep report URLs out of access logs. Isolate capture from internal networks and host secrets with outbound firewall rules before allowing untrusted users. The application restricts Chromium to HTTPS via a public IPv4 CONNECT proxy and blocks service workers, popups and WebSockets. It has no built-in user accounts or tenant isolation.

Submit only non-sensitive public URLs. Reports include URLs, screenshots, objective and derived findings. Anyone with network access and the random link can read a report for 30 days. Expired rows are purged on the next successful analysis. Browser history stores up to 40 links. Loopback links work on this computer only.
