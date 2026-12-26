# Standalone backend for the Netlify workspace

Target a fresh, dedicated Ubuntu 24.04 VM with Python 3.12, such as an available Always Free A1 allocation. Check the provider quota before creating resources. Use the home region and stay within free limits including existing resources. This installer does not provision or upgrade cloud resources.

Use a public DNS hostname pointing at the VM. Allow TCP 80 and 443 for certificate validation and HTTPS. Restrict SSH to the administrator. Do not expose 8000, 5432 or 8888. Do not place cloud credentials or local report data on this VM. Review the host policy and the installer before running it.

Create a small source archive from the repository root with `git archive -o data/backend.tar.gz HEAD api models search requirements.txt deploy`. Extract it on the VM. From the extracted root run `sudo bash deploy/ubuntu.sh YOUR_API_HOSTNAME`. Certbot prompts for certificate registration. The installer is for a new host only. It creates a local PostgreSQL role and database, installs the trained models, Playwright and search dependencies, and configures systemd and nginx. PostgreSQL uses local peer authentication. The API uses a single process and binds only to loopback. Keep regular database backups. Inspect errors with `sudo journalctl -u attentionmap-api -u attentionmap-search`. Do not disable Chromium sandboxing.

The intended demo is public. Nginx limits traffic per IP and restricts routes. CORS scopes browser reads to the Netlify site, and does not replace authentication. Use only public, non-sensitive URLs. Report links grant read access to anyone holding the link. Do not use this setup for confidential data.

Before switching Netlify, verify HTTPS, /api/health, cross-origin preflight, live capture and SSE, saved reports and search on the VM. Confirm the host firewall isolates private networks and metadata. Run `NEXT_PUBLIC_API_ORIGIN=https://YOUR_API_HOSTNAME node build-netlify.mjs` locally, then deploy only the printed out directory to the existing Netlify site. Verify a fresh browser session on a second device can generate and reopen a report. The backend is independent of the build computer.
