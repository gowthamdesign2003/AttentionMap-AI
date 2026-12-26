FROM python:3.12-slim-bookworm
ENV ATTENTIONMAP_COMPACT=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 ca-certificates
RUN grep -E '^(pillow|playwright)==' requirements.txt > capture.txt && \
    pip install --no-cache-dir -r capture.txt && \
    playwright install --with-deps chromium --only-shell && \
    useradd --create-home --uid 10001 capture
COPY api/__init__.py api/capture.py api/document.py api/
COPY deploy/render_probe.py .
USER capture
CMD ["python", "render_probe.py"]
