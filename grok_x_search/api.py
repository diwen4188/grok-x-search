"""Minimal client for the xAI Responses API with the ``x_search`` tool.

Uses only the Python standard library (``urllib``) — no third-party
dependencies. The API key is read from the ``XAI_API_KEY`` environment
variable and is never written to disk by this module.

API shape (verified against xAI docs, 2026-12-05):

- Endpoint: ``POST https://api.x.ai/v1/responses``
- Auth: ``Authorization: Bearer <XAI_API_KEY>``
- Body: ``{"model": "grok-4.7", "input": "<prompt>",
  "tools": [{"type": "x_search", ...}]}``
- ``x_search`` tool fields: ``allowed_x_handles`` (max 20, no ``@``),
  ``excluded_x_handles`` (max 20, mutually exclusive with allowed),
  ``from_date`` / ``to_date`` (``YYYY-MM-DD``).
- Citations come back as ``url_citation`` annotations on the message
  ``output_text`` content, and the answer text usually also contains
  inline Markdown links such as ``[[1]](https://x.com/...)``.

Note: the older chat-completions ``search_parameters`` Live Search API
was deprecated by xAI (docs state deprecation by 2026-01-12), so this
client uses the current Responses API instead.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

API_URL = "https://api.x.ai/v1/responses"
DEFAULT_MODEL = "grok-4.7"

# Matches Markdown links: [text](https://x.com/handle/status/123)
_MD_LINK_RE = re.compile(
    r"\[[^\]]*\]\((https?://(?:x\.com|twitter\.com)/[^)\s]+)\)"
)
# Matches the [[n]](url) form Grok often emits for citations.
_BRACKET_LINK_RE = re.compile(
    r"\[\[[^\]]*\]\]\((https?://(?:x\.com|twitter\.com)/[^)\s]+)\)"
)


class GrokXSearchError(Exception):
    """Raised for missing configuration or xAI API errors."""


def build_request(
    query: str,
    *,
    model: str = DEFAULT_MODEL,
    handles: list[str] | None = None,
    exclude: list[str] | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    limit: int = 10,
    lang: str | None = None,
) -> dict:
    """Build the JSON body for a ``POST /v1/responses`` X search call."""
    if handles and exclude:
        raise ValueError(
            "allowed_x_handles and excluded_x_handles cannot be used together"
        )
    tool: dict = {"type": "x_search"}
    if handles:
        tool["allowed_x_handles"] = [h.lstrip("@") for h in handles]
    if exclude:
        tool["excluded_x_handles"] = [h.lstrip("@") for h in exclude]
    if from_date:
        tool["from_date"] = from_date
    if to_date:
        tool["to_date"] = to_date

    prompt = (
        f"Search X for the most relevant recent posts about: {query}\n"
        f"List up to {limit} posts. For each post, give the author handle, "
        "the post date, and the post link, then write a short summary of "
        "what people are saying."
    )
    if lang:
        prompt += f"\nAnswer in {lang}."
    return {"model": model, "input": prompt, "tools": [tool]}


def _handle_from_url(url: str) -> str | None:
    """Extract the X handle from a post URL, e.g. x.com/elonmusk/status/.."""
    m = re.match(r"https?://(?:x\.com|twitter\.com)/([^/?#]+)/status/\d+", url)
    return m.group(1) if m else None


def parse_response(data: dict, *, limit: int = 10) -> dict:
    """Parse a raw ``/v1/responses`` JSON body into summary + posts.

    Returns ``{"summary": str, "posts": [...], "usage": dict}`` where each
    post is ``{"handle": str|None, "date": str|None, "url": str,
    "title": str|None}``. Dates are not part of the citation payload, so
    ``date`` is ``None`` unless the answer text states one — the field is
    kept so callers can fill it from the summary if needed.
    """
    texts: list[str] = []
    annotations: list[dict] = []
    for item in data.get("output", []) or []:
        if item.get("type") != "message":
            continue
        for part in item.get("content", []) or []:
            if part.get("type") == "output_text":
                texts.append(part.get("text", ""))
                annotations.extend(part.get("annotations", []) or [])

    summary = "\n".join(t for t in texts if t).strip()

    posts: list[dict] = []
    seen: set[str] = set()

    def _add(url: str, title: str | None) -> None:
        url = url.rstrip(".,)")
        if url in seen:
            return
        seen.add(url)
        handle = _handle_from_url(url)
        if handle is None:
            return  # Only X post links count as posts.
        posts.append(
            {"handle": handle, "date": None, "url": url, "title": title}
        )

    for ann in annotations:
        if ann.get("type") == "url_citation" and ann.get("url"):
            _add(ann["url"], ann.get("title"))
    # Fallback: inline Markdown links in the answer text.
    for pattern in (_BRACKET_LINK_RE, _MD_LINK_RE):
        for url in pattern.findall(summary):
            _add(url, None)

    return {
        "summary": summary,
        "posts": posts[:limit],
        "usage": data.get("usage", {}) or {},
    }


def search(
    query: str,
    *,
    api_key: str | None = None,
    model: str = DEFAULT_MODEL,
    handles: list[str] | None = None,
    exclude: list[str] | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    limit: int = 10,
    lang: str | None = None,
    timeout: int = 120,
) -> dict:
    """Run one X search and return the parsed result (see parse_response)."""
    key = api_key or os.environ.get("XAI_API_KEY")
    if not key:
        raise GrokXSearchError(
            "XAI_API_KEY is not set. Export it first:\n"
            '  export XAI_API_KEY="your-key-here"\n'
            "Get a key at https://console.x.ai/ (API keys)."
        )
    payload = build_request(
        query,
        model=model,
        handles=handles,
        exclude=exclude,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        lang=lang,
    )
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise GrokXSearchError(
            f"xAI API returned HTTP {exc.code}: {body[:500]}"
        ) from exc
    except urllib.error.URLError as exc:
        raise GrokXSearchError(f"Could not reach {API_URL}: {exc}") from exc
    return parse_response(data, limit=limit)
