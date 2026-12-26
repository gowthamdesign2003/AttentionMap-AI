#!/usr/bin/env bash
# Run on a fresh dedicated Ubuntu 24.04 VM, from the repository root.
set -euo pipefail
[[ $EUID == 0 && -f models/saliency.pt && -f deploy/nginx.conf ]] || exit 1
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || exit 1
host=${1:?Pass a public DNS hostname pointing at this server}
[[ $host =~ ^[a-z0-9][a-z0-9.-]+\.[a-z]{2,}$ && $host != *..* ]] || exit 1
base=/opt/attentionmap
if [[ -e $base ]] || id attentionmap >/dev/null 2>&1; then
  echo "Refusing to overwrite an existing installation." >&2
  exit 1
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3-venv curl ca-certificates postgresql nginx certbot python3-certbot-nginx
useradd --system --home-dir "$base" --shell /usr/sbin/nologin attentionmap
install -d "$base" "$base/models"
cp -R api search requirements.txt "$base/"
cp models/{encoder.sha256,industry.npz,saliency.pt} "$base/models/"
python3 -m venv "$base/.bootstrap"
"$base/.bootstrap/bin/pip" install uv==0.14.0
export UV_NO_MANAGED_PYTHON=1
export PATH="$base/.bootstrap/bin:$PATH"
(
  cd "$base"
  uv venv --python /usr/bin/python3 .venv
  uv pip install --python .venv/bin/python --torch-backend cpu -r requirements.txt
  .venv/bin/python api/setup_encoder.py
  .venv/bin/python search/install.py
  PLAYWRIGHT_BROWSERS_PATH="$base/browsers" .venv/bin/playwright install --with-deps chromium --only-shell
)
# Ubuntu restricts user namespaces. Scope the exception to the root-owned
# browser executable so Playwright can keep the Chromium sandbox enabled.
if [[ -f /proc/sys/kernel/apparmor_restrict_unprivileged_userns ]] && grep -qx 1 /proc/sys/kernel/apparmor_restrict_unprivileged_userns; then
  chrome=$(find "$base/browsers" -type f \( -name chrome-headless-shell -o -name headless_shell \) -executable -print -quit)
  [[ -n $chrome && $(stat -c %u "$chrome") == 0 ]]
  cat > /etc/apparmor.d/attentionmap-chromium <<PROFILE
abi <abi/4.0>,
include <tunables/global>
profile attentionmap-chromium "$chrome" flags=(unconfined) {
  userns,
}
PROFILE
  apparmor_parser -r /etc/apparmor.d/attentionmap-chromium
fi
install -d -o attentionmap -g attentionmap "$base/data/search-cache" "$base/.cache"
systemctl enable --now postgresql
runuser -u postgres -- createuser attentionmap
runuser -u postgres -- createdb --owner=attentionmap attentionmap
for service in search api; do
  cmd="data/search-env/bin/python search/serve.py"
  if [[ $service == api ]]; then
    cmd=".venv/bin/python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers"
  fi
  cat > "/etc/systemd/system/attentionmap-$service.service" <<UNIT
[Unit]
After=network-online.target postgresql.service
Wants=network-online.target
[Service]
User=attentionmap
WorkingDirectory=$base
Environment=HOME=$base
Environment=DATABASE_URL=postgresql:///attentionmap
Environment=ATTENTIONMAP_FRONTEND_ORIGIN=https://attentionmap-ai.netlify.app
Environment=PLAYWRIGHT_BROWSERS_PATH=$base/browsers
Environment=HF_HUB_OFFLINE=1
Environment=OMP_NUM_THREADS=2
Environment=OPENBLAS_NUM_THREADS=1
ExecStart=$base/$cmd
Restart=on-failure
RestartSec=10
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths=$base/.cache $base/data/search-cache
NoNewPrivileges=true
IPAddressDeny=169.254.0.0/16 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 fc00::/7 fe80::/10
[Install]
WantedBy=multi-user.target
UNIT
done
systemctl daemon-reload
systemctl enable --now attentionmap-search attentionmap-api
curl --max-time 5 --retry 30 --retry-delay 3 --retry-connrefused -fsS http://127.0.0.1:8000/api/health
certbot certonly --nginx -d "$host"
sed "s/HOSTNAME_HERE/$host/g" deploy/nginx.conf > /etc/nginx/conf.d/attentionmap.conf
nginx -t
systemctl reload nginx
curl --resolve "$host:443:127.0.0.1" -fsS "https://$host/api/health"
