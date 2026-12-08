from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count

HOT_URL = "https://api.juejin.cn/content_api/v1/content/article_rank?category_id=1&type=hot"
THIN = "掘金热榜只提供标题、作者和热度，正文在原文页。"


def parse_juejin(payload: object) -> list[HotItem]:
    if not isinstance(payload, dict) or payload.get("err_no") not in (0, "0"):
        raise SourceError("掘金没有返回文章热榜。")
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise SourceError("掘金热榜格式无法识别。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        content = row.get("content") if isinstance(row.get("content"), dict) else {}
        title = clean_text(content.get("title"))
        content_id = clean_text(content.get("content_id"))
        if not title or not content_id.isdigit():
            continue
        author = row.get("author") if isinstance(row.get("author"), dict) else {}
        counter = row.get("content_counter") if isinstance(row.get("content_counter"), dict) else {}
        brief = clean_text(content.get("brief"))
        heat = fmt_count(counter.get("view"), "阅读") or fmt_count(counter.get("hot_rank"), "热度")
        items.append(
            HotItem(
                id=content_id,
                rank=len(items) + 1,
                title=title,
                url=f"https://juejin.cn/post/{content_id}",
                heat=heat,
                summary=clip(brief, 110) if brief else None,
                content=clip(brief, 1200) if brief else None,
                author=clean_text(author.get("name")) or None,
                thin=not brief,
                thin_reason=None if brief else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class JuejinSource(Source):
    id = "juejin"
    name = "掘金"
    blurb = "掘金文章热榜"
    accent = "#1e80ff"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            HOT_URL,
            referer="https://juejin.cn/hot/articles",
            origin="https://juejin.cn",
        )
        return parse_juejin(payload)


juejin = JuejinSource()
