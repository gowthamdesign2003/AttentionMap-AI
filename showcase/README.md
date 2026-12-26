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
