"""Private SearXNG process. Keep search queries out of access logs."""

import os
import secrets
import sys
from pathlib import Path

base = Path(__file__).resolve().parent
source = base.parent / "data/searxng"
os.chdir(source)
sys.path.insert(0, str(source))
os.environ.update(
    SEARXNG_SETTINGS_PATH=str(base / "settings.yml"),
    SEARXNG_SECRET=secrets.token_hex(32),
    SEARXNG_DATA_PATH=str(base.parent / "data/search-cache"),
)

from searx.webapp import app
from werkzeug.serving import WSGIRequestHandler, make_server


class Quiet(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        return


make_server(
    "127.0.0.1", 8888, app, threaded=True, request_handler=Quiet
).serve_forever()
