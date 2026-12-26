# AttentionMap AI · 55-second launch cut

[Download the launch video](https://raw.githubusercontent.com/gowthamdesign2003/AttentionMap-AI/main/showcase/exports/AttentionMap-AI-Launch.mp4) · [English captions](exports/AttentionMap-AI-Launch.en.srt)

Would visitors notice the consultation button? This edit follows that question through the recorded IOES session. The heatmap appears at 0:11, followed by visual hierarchy, the SEO audit, device previews and competitor comparisons. Processing waits are compressed. The results are model estimates from the original walkthrough.

Run `bash launch.sh --preview` inside `showcase/` with the local recording kit, then `bash launch.sh` for the export and decode check. The launch edit uses its own timeline, English synthetic narration and output files. Each row in `launch-edit.json` specifies the source marker, timeline start, source in and out, zoom and crop anchor. Intro positions are in frames, all other positions are in seconds.

# AttentionMap AI · IOES walkthrough

[Download the 1080p MP4](https://github.com/gowthamdesign2003/AttentionMap-AI/raw/refs/heads/main/showcase/exports/AttentionMap-AI-IOES.mp4) · [English subtitles](exports/AttentionMap-AI-IOES.en.srt)

This 1:58 walkthrough shows how UI/UX designers, developers and businesses can evaluate a real site against a goal. It opens on [IOES](https://ioes.in/) and follows the consultation link through the analysis. It uses English synthetic narration, with no title cards, music or burned-in captions.

| Time | What to look for |
| --- | --- |
| 0:00 | Scroll through IOES for three seconds, copy the address, switch tabs, paste and click Analyze Website. |
| 0:08 | Follow the shortened capture sequence, review the site-specific brief and choose Free Consultation. |
| 0:23 | Generate the report across three screen sizes. |
| 0:28 | Inspect the SEO audit and the heading recommendation. Search position was unverified. |
| 0:40 | Compare first impression and full-page estimates. The model predicts attention without tracking visitors. |
| 0:50 | Compare desired attention and the gap, then change opacity and zoom. |
| 1:03 | Follow visual hierarchy recommendations to individual elements. |
| 1:15 | Compare Our Services with the homepage and switch devices. |
| 1:30 | Review automatic competitor discovery and heading structure. |
| 1:39 | Share the report, compare designs under one goal and reopen the comparison from history. |

### Production notes

The opening is a separate recording of IOES and the live Netlify app in a two-tab Electron browser. The processing and report footage comes from the original recorded IOES session. Results reflect that session, including its audience and competitors. Processing waits are condensed. The app and its analysis data are unchanged.

To record the opening from this directory, install Electron with `npm install --prefix work/browser electron@41.10.7` and run `work/browser/node_modules/.bin/electron intro.cjs --preview`. Inspect `work/intro/proof.jpg`. Running without `--preview` replaces the opening frames, copies the public URL to the system clipboard and submits it to the public app. Keep the browser profile and all raw takes private.

From `showcase/`, use Node 24, the locked npm dependencies and the project's Python environment on Apple Silicon. With the local takes in `work/intro/` and `work/final/` and the WAV file listed in `ioes-voice.json` under `work/`, run `bash ioes.sh --preview` to inspect `work/ioes-proof.jpg`, then `bash ioes.sh` for the full render and decode check. The optional SRT is generated alongside the MP4. Raw takes and voice assets stay local.

To capture a new session, run the complete application on port 3100 and use `TAKE=new-session ../.venv/bin/python walk.py`. Review the new recording before substituting it for `work/final/`. Page content, suggested objectives, timings and search results may change. Check selectors, edit points and voice cues against the new evidence.

---

# AttentionMap AI · Design with intelligence

An 86-second, 30 fps product film by Gowtham L. Both edits use the same English narration, timed text and original ambient score. The wide master is 1920 × 1080 and the social master is 1080 × 1350. Both use H.264 and stereo AAC with the MP4 index at the beginning.

## Downloads

- [Landscape video · 1920 × 1080](https://github.com/gowthamdesign2003/AttentionMap-AI/raw/refs/heads/main/showcase/exports/AttentionMap-AI-Wide.mp4)
- [Social video · 1080 × 1350](https://github.com/gowthamdesign2003/AttentionMap-AI/raw/refs/heads/main/showcase/exports/AttentionMap-AI-Social.mp4)
- [English subtitles](exports/AttentionMap-AI.en.srt)

## Production

The edit follows the Beginner’s Guide objective on Python.org. The opening uses the product's focus mark and wordmark. Playwright recorded the local website analysis, then opened a saved report for the same site and goal with its About page already analyzed. Loading time is compressed. The report footage uses the saved analysis consistently. The cursor, camera, titles and captions are editorial layers. The underlying screens are actual application captures.

The film compares the guide region across predicted attention, desired attention and the gap. Predictions are model estimates. The recorded site has a banner over that region. Its effect on users would need to be tested. The comparison shows potential competitors that local search and verification returned. SEO scores come from the application's checklist and do not establish search rank. Local inference refers to the app. The English synthetic narration and original music were produced separately with Sound for the film.

## Reproduce this edit on Apple Silicon

Work inside `showcase/`. The local production kit contains the recorded assets, voice and music. Git tracks the edit, script, capture tools and dependency lock. The two finished videos and English subtitles are in `exports/`. The production kit, raw recordings, private continuation files and temporary files stay out of Git. Keep the kit to reproduce the exact recorded session even after its share link expires.

1. Install Node 24 and the project's Playwright Chromium. Run `npm ci` then `npm run setup`. Setup copies the Remotion TypeScript source `film.tsx.in` to `film.tsx` so the main Next.js build has no dependency on film packages in a clean checkout.
2. Keep the supplied `public/` frames, `work/page*.webm`, `work/narration.wav` and `work/score.wav`. Run `bash prepare.sh` to extract the progress sequences, copy fonts and create the 48 kHz mix. The original score has a quiet tail, so the mix crossfades two excerpts over four seconds.
3. Run `npm run check` and `npm run preview`. Review the numbered Wide and Social JPEGs in `work/`. For changes edit `film.tsx.in`, rerun setup, and update the timed narration text in `script.json` if needed.
4. Run `npm run render` and `npm run verify`. To render a single format, run `bash render.sh Wide` or `bash render.sh Social`. Verification decodes all frames, checks the streams and duration, writes the optional SRT sidecar and makes contact sheets. The MP4s already contain visible captions.

For a fresh recording, use a separate copy of the kit and move old WebMs out of the work directory. Start the application, generate a Python.org homepage report with the Beginner’s Guide objective and open its About page. Export the homepage share token as `REPORT`. Run `../.venv/bin/python record.py` and `../.venv/bin/python detail.py`. These record the live session and full-resolution edit frames. Review the new evidence, loading clip offsets, page labels and camera coordinates before editing. Sites and search results change.
