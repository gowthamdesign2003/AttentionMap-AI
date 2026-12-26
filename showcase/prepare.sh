set -eu
source paths.sh
cp node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2 public/sans.woff2
cp node_modules/@fontsource/instrument-serif/files/instrument-serif-latin-400-normal.woff2 public/roman.woff2
cp node_modules/@fontsource/instrument-serif/files/instrument-serif-latin-400-italic.woff2 public/italic.woff2
$FF -y -v error -ss 8.8 -i work/page*.webm -vf fps=15 -frames:v 21 -q:v 2 -start_number 0 public/wait%d.jpg
$FF -y -v error -ss 20 -i work/page*.webm -vf fps=15 -frames:v 20 -q:v 2 -start_number 0 public/proc%d.jpg
$FF -v error -y -i work/score.wav -i work/narration.wav -filter_complex '[0:a]asplit=2[a][b];[a]atrim=end=40[a1];[b]atrim=start=10:end=60,asetpts=PTS-STARTPTS[b1];[a1][b1]acrossfade=d=4:c1=qsin:c2=qsin,afade=t=out:st=83:d=3,loudnorm=I=-30:TP=-9:LRA=8,aresample=48000[m];[1:a]highpass=f=70,loudnorm=I=-16:TP=-2:LRA=7,aresample=48000[v];[v][m]amix=inputs=2:normalize=0,alimiter=limit=0.92:level=0,atrim=end=86[mix]' -map '[mix]' -ar 48000 work/mix.wav
