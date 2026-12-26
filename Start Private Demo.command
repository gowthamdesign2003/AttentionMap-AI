#!/bin/bash
set -e
cd "$(dirname "$0")"
if ! command -v node >/dev/null; then
  export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
  if [[ -f "$HOME/.nvm/nvm.sh" ]]; then
    export NVM_DIR="$HOME/.nvm"
    source "$NVM_DIR/nvm.sh"
  fi
fi
worker=""
bridge=""
cleanup() {
  if [[ -n "$bridge" ]]; then kill "$bridge" 2>/dev/null || true; fi
  if [[ -n "$worker" ]]; then kill "$worker" 2>/dev/null || true; fi
}
trap cleanup EXIT
trap 'exit 0' INT TERM HUP
ready() { curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8000/api/health 2>/dev/null | grep -q '"ready":true'; }
if ! ready; then
  .venv/bin/python run.py &
  worker=$!
  for i in {1..180}; do
    kill -0 "$worker"
    if ready; then break; fi
    sleep 1
  done
  ready || exit 1
fi
running() {
  curl --noproxy '*' --max-time 2 -s -o /dev/null -w '%{redirect_url}' http://127.0.0.1:8310/ |
    grep -Eq '^https://attentionmap-ai[.]netlify[.]app/#mac=[0-9a-f]{64}$'
}
if running && [[ -z "$worker" ]]; then
  open http://127.0.0.1:8310/
  exit 0
fi
if ! running; then
  .venv/bin/python mac_demo.py &
  bridge=$!
fi
for i in {1..30}; do
  if [[ -n "$bridge" ]]; then kill -0 "$bridge"; fi
  if running; then
    echo "Keep this window open. Press Ctrl+C to stop the demo."
    open http://127.0.0.1:8310/
    wait "${bridge:-$worker}"
    exit
  fi
  sleep 1
done
exit 1
