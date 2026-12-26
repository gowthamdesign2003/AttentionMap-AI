FROM python:3.12-slim-bookworm
ENV ATTENTIONMAP_COMPACT=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 ca-certificates
RUN grep -E '^(pillow|playwright)==' requirements.txt > capture.txt && \
    pip install --no-cache-dir -r capture.txt && \
    playwright install --with-deps chromium --only-shell && \
    useradd --create-home --uid 10001 capture
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1 MALLOC_ARENA_MAX=2 UV_NO_MANAGED_PYTHON=1
RUN apt-get update && apt-get install -y --no-install-recommends curl && \
    pip install --no-cache-dir uv==0.14.0
COPY search/ search/
RUN python search/install.py && mkdir -p data/search-cache && chown capture data/search-cache
# KeyBERT uses our local float32 MiniLM adapter instead of installing PyTorch.
RUN grep -E '^(fastapi|uvicorn|psycopg|psycopg-binary|pydantic|numpy|scipy|scikit-learn|tldextract|httpx|spacy|opencv-python-headless|rich|safetensors|tokenizers|beautifulsoup4|defusedxml|protego|packaging)==|^en-core-web-sm ' requirements.txt > runtime.txt && \
    uv pip install --system --no-cache -r runtime.txt && \
    uv pip install --system --no-deps --no-cache keybert==0.9.0
COPY models/encoder.sha256 models/
COPY api/setup_encoder.py api/
RUN python api/setup_encoder.py && python -c "from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS as s;print(*sorted(s),sep=chr(10))" > models/stopwords.txt
COPY models/industry.npz models/saliency.npz models/
# SearXNG checks for git metadata even when installed from a source archive.
RUN apt-get update && apt-get install -y --no-install-recommends git
COPY api/ api/
# Return large freed request buffers to Linux even after repeated report reads.
ENV MALLOC_TRIM_THRESHOLD_=131072 MALLOC_MMAP_THRESHOLD_=131072
USER capture
RUN python -c "import api.main; from api.analysis import load; load(); from api.business import models; models()"
CMD ["sh","-c","exec python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-10000} --no-access-log --no-proxy-headers"]
