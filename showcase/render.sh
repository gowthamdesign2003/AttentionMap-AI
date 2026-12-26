#!/bin/bash
set -eu
source paths.sh
for id in "$@"; do
 node_modules/.bin/remotion render film.tsx "$id" "work/$id.mp4" --browser-executable="$CHROME" --concurrency=3 --codec=h264 --crf=15 --jpeg-quality=97 --pixel-format=yuv420p --muted --log=info >work/render-$id.log 2>&1
 bash finish.sh "$id"
done
