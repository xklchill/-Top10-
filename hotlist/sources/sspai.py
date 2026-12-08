from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_ts

HOT_URL = "https://sspai.com/api/v1/article/tag/page/get?limit=15&offset=0&tag=%E7%83%AD%E9%97%A8%E6%96%87%E7%AB%A0"
THIN = "这篇少数派热门文章没有摘要，可以打开原文。"


def parse_sspai(payload: object) -> list[HotItem]:
    if not isinstance(payload, dict) or payload.get("error") not in (0, "0", None):
        raise SourceError("少数派没有返回热门文章。")
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise SourceError("少数派热门格式无法识别。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("title"))
        article_id = row.get("id")
        if not title or article_id is None:
            continue
        body = clean_text(row.get("summary"))
        author = row.get("author") if isinstance(row.get("author"), dict) else {}
        items.append(
            HotItem(
                id=str(article_id),
                rank=len(items) + 1,
                title=title,
                url=f"https://sspai.com/post/{article_id}",
                heat=fmt_count(row.get("like_count"), "喜欢"),
                summary=clip(body, 90) if body else None,
                content=clip(body, 1200) if body else None,
                author=clean_text(author.get("nickname")) or None,
                time=fmt_ts(row.get("released_time")),
                thin=not body,
                thin_reason=None if body else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class SspaiSource(Source):
    id = "sspai"
    name = "少数派"
    blurb = "少数派热门文章"
    accent = "#e85d04"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            HOT_URL,
            referer="https://sspai.com/",
            origin="https://sspai.com",
        )
        return parse_sspai(payload)


sspai = SspaiSource()
