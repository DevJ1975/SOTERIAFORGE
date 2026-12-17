#!/bin/bash
# enc.sh <name> <crop w:h:x:y> <start> <dur> <outwidth> [posterAt]
set -e
n=$1; crop=$2; ss=$3; t=$4; w=$5; pa=${6:-1}
src=$(ls raw/$n/*.webm | head -1)
mkdir -p out
vf="crop=$crop,fps=20,scale=$w:-2:flags=lanczos"
ffmpeg -v error -y -ss $ss -t $t -i $src -vf "$vf" -an -c:v libvpx-vp9 -b:v 0 -crf 48 -row-mt 1 -deadline good -cpu-used 2 out/$n.webm
ffmpeg -v error -y -ss $ss -t $t -i $src -vf "$vf,format=yuv420p" -an -c:v libx264 -preset slow -crf 33 -movflags +faststart -profile:v high out/$n.mp4
ffmpeg -v error -y -ss $(echo "$ss+$pa"|bc) -i $src -frames:v 1 -vf "crop=$crop,scale=$w:-2:flags=lanczos" -c:v libwebp -quality 78 out/$n.webp
ls -la out/$n.*
ffprobe -v error -select_streams v -show_entries stream=width,height -of csv=p=0 out/$n.mp4
