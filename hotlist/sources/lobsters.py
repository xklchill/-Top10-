from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import APP_UA, Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_iso, http_url

HOT_URL = "https://lobste.rs/hottest.json"
THIN = "这条 Lobsters 没有正文，讨论在原帖。"


def parse_lobsters(payload: object) -> list[HotItem]:
    if not isinstance(payload, list):
        raise SourceError("Lobsters 热帖格式无法识别。")

    items: list[HotItem] = []
    for row in payload:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("title"))
        short_id = clean_text(row.get("short_id"))
        comments = http_url(row.get("comments_url")) or http_url(row.get("short_id_url"))
        external = http_url(row.get("url"))
        url = external or comments
        if not title or not short_id or not url:
            continue
        body = clean_text(row.get("description_plain") or row.get("description"))
        tags = row.get("tags") if isinstance(row.get("tags"), list) else []
        category = clean_text(tags[0]) if tags else ""
        heat_bits = [
            bit
            for bit in (
                fmt_count(row.get("score"), "分"),
                fmt_count(row.get("comment_count"), "评论"),
            )
            if bit
        ]
        items.append(
            HotItem(
                id=short_id,
                rank=len(items) + 1,
                title=title,
                url=url,
                discuss_url=comments if external and comments and comments != external else None,
                heat=" · ".join(heat_bits) or None,
                summary=clip(body, 110) if body else None,
                content=clip(body, 2000) if body else None,
                category=category or None,
                author=clean_text(row.get("submitter_user")) or None,
                time=fmt_iso(row.get("created_at") if isinstance(row.get("created_at"), str) else ""),
                thin=not body,
                thin_reason=None if body else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class LobstersSource(Source):
    id = "lobsters"
    name = "Lobsters"
    blurb = "Lobsters 最热"
    accent = "#ac130d"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(client, HOT_URL, user_agent=APP_UA)
        return parse_lobsters(payload)


lobsters = LobstersSource()
