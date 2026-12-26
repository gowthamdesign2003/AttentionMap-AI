#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p exports work
cp launch.mts.in work/launch.mts
node work/launch.mts
../.venv/bin/python ioes_video.py --launch --check
if [[ ${1:-} == --preview ]]; then exit 0; fi
../.venv/bin/python ioes_video.py --launch
../.venv/bin/python ioes_mix.py --launch
source paths.sh
video=exports/AttentionMap-AI-Launch.mp4
"$FP" -v error -show_entries stream=codec_name,width,height,nb_frames,r_frame_rate,duration:format=size "$video"
"$FF" -xerror -v error -i "$video" -f null -
