#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
cp timeline.mts.in work/timeline.mts
node work/timeline.mts
mkdir -p exports
../.venv/bin/python ioes_video.py --check
if [[ ${1:-} == --preview ]]; then exit 0; fi
../.venv/bin/python ioes_video.py
../.venv/bin/python ioes_mix.py
source paths.sh
video=exports/AttentionMap-AI-IOES.mp4
"$FP" -v error -show_entries stream=codec_name,width,height,nb_frames,r_frame_rate,duration:format=size "$video"
"$FF" -xerror -v error -i "$video" -f null -
