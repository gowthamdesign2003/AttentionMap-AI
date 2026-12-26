# AttentionMap AI · IOES walkthrough

[Download the 1080p MP4](https://github.com/gowthamdesign2003/AttentionMap-AI/raw/refs/heads/main/showcase/exports/AttentionMap-AI-IOES.mp4) · [English subtitles](exports/AttentionMap-AI-IOES.en.srt)

This 3-minute, 10-second edit starts inside AttentionMap AI and follows a real analysis of [IOES](https://ioes.in/). The English voice track combines new and previously recorded synthetic narration. Some controls, including sharing and history, are shown without a spoken description. Processing waits are shortened. There are no title cards, music or burned-in captions.

| Time | What to look for |
| --- | --- |
| 0:00 | Enter the URL and follow capture progress. |
| 0:15 | Review the suggested brief. The original audience missed the site's purpose, so the operator specifies students in India planning to study abroad and selects Free Consultation. |
| 0:34 | Generate the report for three screen sizes. The first preview arrives while other checks continue. |
| 0:43 | Inspect the homepage SEO checklist (94/100) and the recommendation to use an H2 for the university deposit refund article. No search position was verified. |
| 1:00 | Compare predicted attention with the goal, inspect the first screen and other sections, then check the gap at the consultation link. The model estimates attention. It does not record eye movements or conversions. |
| 1:35 | Reduce overlay opacity and zoom in. Follow the hierarchy recommendation to inspect contrast on the LinkedIn link. |
| 2:03 | Analyze Our Services on demand, compare page scores, switch devices and reopen the saved homepage. |
| 2:29 | Inspect candidate sites returned by automatic discovery. Glion Overseas scored 69/100 on the same checklist yet did better on heading order. Relevance measures the match to the business, independently of SEO. |
| 2:40 | Copy the share link, then compare the homepage and Services side by side. Both now use the same consultation goal, so the Services alignment can differ from its standalone report. |
| 2:59 | Revisit the brief, reopen the comparison from history and check How it works. |

### Production notes

The export uses H.264 and AAC at 1920 × 1080 and 30 fps. The camera moves and cursor follow recorded Chromium frames and browser pointer targets. No application code or analysis responses were changed.

From `showcase/`, use Node 24, the locked npm dependencies and the project's Python environment on Apple Silicon. With the original local takes in `work/final/` and WAV files listed in `ioes-voice.json` under `work/`, run `bash ioes.sh --preview` to inspect `work/ioes-proof.jpg`, then `bash ioes.sh` for the full render and decode check. The optional SRT is generated alongside the MP4. Raw takes and voice assets stay local.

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
