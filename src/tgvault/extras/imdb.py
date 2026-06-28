"""Slim IMDb title lookup (inspired by StreamVault's imdb_search).

Used to enrich a media library with poster/year/rating. Uses IMDb's public
suggestion endpoint; no API key required. Best-effort and optional.
"""

from __future__ import annotations

import httpx

_SUGGEST = "https://v2.sg.media-imdb.com/suggestion/{first}/{query}.json"


async def search_titles(query: str, limit: int = 8) -> list[dict]:
    """Return a list of {id, title, year, kind, poster} matches for `query`."""
    q = query.strip()
    if not q:
        return []
    url = _SUGGEST.format(first=q[0].lower(), query=q.replace(" ", "%20"))
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.get(url, headers={"User-Agent": "TgVault/1.0"})
            r.raise_for_status()
            data = r.json()
        except Exception:
            return []
    out: list[dict] = []
    for item in data.get("d", [])[:limit]:
        img = item.get("i") or {}
        out.append(
            {
                "id": item.get("id"),
                "title": item.get("l"),
                "year": item.get("y"),
                "kind": item.get("q"),
                "stars": item.get("s"),
                "poster": img.get("imageUrl"),
            }
        )
    return out
