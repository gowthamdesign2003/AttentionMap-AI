#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
zip -q -1 showcase/work/exports-temp.zip showcase/{README.md,.gitignore,package.json,package-lock.json,tsconfig.json,film.tsx.in,script.json,preview.mjs,*.py,*.sh} showcase/licenses/*.txt showcase/public/*.{woff2,jpg} showcase/work/{page*.webm,detail/page*.webm,narration.wav,score.wav}
mv showcase/work/exports-temp.zip showcase/exports/AttentionMap-AI-Production.zip
unzip -tq showcase/exports/AttentionMap-AI-Production.zip
