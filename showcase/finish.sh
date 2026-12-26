#!/bin/bash
set -eu
source paths.sh
id=$1
# Remotion renders full-range BT.601 on this build. Convert sample values for HD video.
$FF -y -v error -i "work/$id.mp4" -i work/mix.wav -map 0:v -map 1:a \
 -vf 'scale=in_range=auto:out_range=tv:in_color_matrix=auto:out_color_matrix=bt709,format=yuv420p' \
 -c:v libx264 -threads 3 -crf 15 -preset veryfast -pix_fmt yuv420p -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
 -c:a aac -ar 48000 -b:a 224k -movflags +faststart -metadata title="AttentionMap AI — Design with intelligence" -metadata artist="Gowtham L." "work/finished-$id.mp4"
mv "work/finished-$id.mp4" "exports/AttentionMap-AI-$id.mp4"
