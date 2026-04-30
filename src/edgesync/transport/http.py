import anyio
import json
from typing import Any, Dict, Optional
from urllib import request as _request
from urllib.error import URLError


class HttpTransport:
    """Lightweight HTTP transport using blocking stdlib calls offloaded to a thread.

    This keeps runtime dependencies minimal while enabling optional HTTP pushes.
    """

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = base_url.rstrip("/") if base_url else None

    async def post(self, path: str, data: Any, headers: Optional[Dict[str, str]] = None) -> None:
        if not self.base_url:
            return
        url = f"{self.base_url}{path if path.startswith('/') else '/'+path}"
        body = json.dumps(data).encode("utf-8")
        request_headers = {"Content-Type": "application/json"}
        if headers:
            request_headers.update(headers)

        def _sync_post() -> None:
            req = _request.Request(url, data=body, headers=request_headers, method="POST")
            with _request.urlopen(req, timeout=10) as resp:
                resp.read()

        try:
            await anyio.to_thread.run_sync(_sync_post)
        except URLError:
            # best-effort: network errors are ignored by default
            return
