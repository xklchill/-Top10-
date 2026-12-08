from __future__ import annotations

import re

import httpx

from hotlist.models import DetailResult, HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, html_to_text

SIDEBAR_URL = "https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar"
DETAIL_URL = "https://cache.thepaper.cn/contentapi/article/detail/{cont_id}"
CONT_ID = re.compile(r"^\d{4,20}$")


def parse_thepaper(payload: dict) -> list[HotItem]:
    if not isinstance(payload, dict) or payload.get("resultCode") != 1:
        raise SourceError("澎湃新闻没有返回热榜。")
    rows = ((payload.get("data") or {}).get("hotNews")) or []
    if not isinstance(rows, list):
        raise SourceError("澎湃热榜格式无法识别。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        cont_id = str(row.get("contId") or "")
        title = clean_text(row.get("name"))
        if not title or not CONT_ID.match(cont_id):
            continue
        node = row.get("nodeInfo") or {}
        category = clean_text(node.get("name")) if isinstance(node, dict) else ""
        when = clean_text(row.get("pubTimeNew") or row.get("pubTime")) or None
        items.append(
            HotItem(
                id=cont_id,
                rank=len(items) + 1,
                title=title,
                url=f"https://www.thepaper.cn/newsDetail_forward_{cont_id}",
                heat=fmt_count(row.get("praiseTimes"), "点赞"),
                category=category or None,
                time=when,
            )
        )
        if len(items) >= 10:
            break
    return items


def parse_thepaper_detail(payload: dict) -> DetailResult:
    detail = ((payload or {}).get("data") or {}).get("contentDetail") or {}
    if not isinstance(detail, dict) or not detail:
        raise SourceError("没有拿到澎湃正文。")
    summary = clean_text(detail.get("summary"))
    raw_content = html_to_text(detail.get("content") or "")
    note = ""
    if len(raw_content) > 2500:
        raw_content = clip(raw_content, 2500)
        note = "正文较长，这里只节选。完整内容请打开原文。"
    author = clean_text(detail.get("author")) or None
    when = clean_text(detail.get("pubTime")) or None
    content = raw_content.strip()
    if note:
        content = f"{content}\n\n{note}" if content else note
    if not summary and not content:
        raise SourceError("澎湃这篇没有可用的摘要或正文。")
    return DetailResult(
        ok=True,
        summary=summary or None,
        content=content or None,
        author=author,
        time=when,
    )


class ThePaperSource(Source):
    id = "thepaper"
    name = "澎湃新闻"
    blurb = "澎湃热新闻"
    accent = "#c0392b"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            SIDEBAR_URL,
            referer="https://www.thepaper.cn/",
        )
        return parse_thepaper(payload)

    async def enrich(self, client: httpx.AsyncClient, item_id: str) -> DetailResult:
        if not CONT_ID.match(item_id):
            return DetailResult(ok=False, error="文章编号不合法。")
        try:
            payload = await request_json(
                client,
                DETAIL_URL.format(cont_id=item_id),
                referer="https://www.thepaper.cn/",
            )
            return parse_thepaper_detail(payload)
        except SourceError as exc:
            return DetailResult(ok=False, error=str(exc))


thepaper = ThePaperSource()
