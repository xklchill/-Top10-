from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_iso

RANK_URL = "https://api.ithome.com/json/newslist/rank"
THIN = "这条 IT之家热榜没有摘要，可以打开原文。"


def article_url(news_id: object) -> str | None:
    text = clean_text(news_id)
    if not text.isdigit() or len(text) <= 3:
        return None
    return f"https://www.ithome.com/0/{text[:-3]}/{text[-3:]}.htm"


def parse_ithome(payload: object) -> list[HotItem]:
    if not isinstance(payload, dict):
        raise SourceError("IT之家热榜格式无法识别。")
    rows = payload.get("channel48rank")
    if not isinstance(rows, list):
        raise SourceError("IT之家没有返回 48 小时热榜。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("title"))
        url = article_url(row.get("newsid"))
        if not title or not url:
            continue
        body = clean_text(row.get("description"))
        items.append(
            HotItem(
                id=clean_text(row.get("newsid")),
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=fmt_count(row.get("hitcount"), "阅读"),
                summary=clip(body, 90) if body else None,
                content=clip(body, 1200) if body else None,
                time=fmt_iso(clean_text(row.get("postdate"))),
                thin=not body,
                thin_reason=None if body else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class IthomeSource(Source):
    id = "ithome"
    name = "IT之家"
    blurb = "IT之家 48 小时热榜"
    accent = "#b01030"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(client, RANK_URL, referer="https://www.ithome.com/")
        return parse_ithome(payload)


ithome = IthomeSource()
