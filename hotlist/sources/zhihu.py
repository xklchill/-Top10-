from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_ts, http_url

HOT_URL = "https://api.zhihu.com/topstory/hot-lists/total?limit=10"
THIN = "知乎这条热榜没有摘要，只留下了标题和问题链接。"


def _question_url(target: dict) -> str | None:
    kind = target.get("type")
    raw_id = target.get("id")
    if raw_id is None:
        return None
    item_id = str(raw_id)
    if kind == "question" and item_id.isdigit():
        return f"https://www.zhihu.com/question/{item_id}"
    if kind == "article" and item_id.isdigit():
        return f"https://zhuanlan.zhihu.com/p/{item_id}"
    raw = target.get("url") or ""
    if isinstance(raw, str) and "api.zhihu.com" in raw:
        return None
    return http_url(raw)


def parse_zhihu(payload: dict) -> list[HotItem]:
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise SourceError("知乎热榜格式无法识别。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        target = row.get("target") or {}
        if not isinstance(target, dict):
            continue
        title = clean_text(target.get("title"))
        url = _question_url(target)
        if not title or not url:
            continue
        excerpt = clean_text(target.get("excerpt"))
        heat = clean_text(row.get("detail_text")) or None
        if not heat:
            heat = fmt_count(target.get("answer_count"), "回答")
        author = clean_text((target.get("author") or {}).get("name"))
        if author in {"", "用户", "匿名用户"}:
            author = None
        items.append(
            HotItem(
                id=str(target.get("id")),
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=heat,
                summary=clip(excerpt, 90) if excerpt else None,
                content=clip(excerpt, 1200) if excerpt else None,
                author=author,
                time=fmt_ts(target.get("created")),
                thin=not excerpt,
                thin_reason=None if excerpt else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class ZhihuSource(Source):
    id = "zhihu"
    name = "知乎热榜"
    blurb = "知乎全站热榜"
    accent = "#0066ff"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            HOT_URL,
            referer="https://www.zhihu.com/hot",
        )
        return parse_zhihu(payload)


zhihu = ZhihuSource()
