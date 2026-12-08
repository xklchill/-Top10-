from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, http_url

# PC 接口带摘要和热度。wise 接口有时把条目再包一层 content，两种都认。
BOARD_URL = "https://top.baidu.com/api/board?platform=pc&tab=realtime"
BADGES = {"新", "热", "沸", "爆"}
THIN = "百度这条热点没有摘要，只提供标题和搜索链接。"


def _iter_rows(payload: dict):
    cards = (payload.get("data") or {}).get("cards") or []
    for card in cards:
        if not isinstance(card, dict):
            continue
        content = card.get("content") or []
        if not isinstance(content, list):
            continue
        for entry in content:
            if not isinstance(entry, dict):
                continue
            if entry.get("word"):
                yield entry
                continue
            nested = entry.get("content")
            if isinstance(nested, list):
                for inner in nested:
                    if isinstance(inner, dict) and inner.get("word"):
                        yield inner


def parse_baidu(payload: dict) -> list[HotItem]:
    if not isinstance(payload, dict) or not payload.get("success", True):
        raise SourceError("百度热搜没有返回数据。")
    items: list[HotItem] = []
    for row in _iter_rows(payload):
        title = clean_text(row.get("word") or row.get("query"))
        url = http_url(row.get("url")) or http_url(row.get("rawUrl")) or http_url(row.get("appUrl"))
        if not title or not url:
            continue
        desc = clean_text(row.get("desc"))
        badge = clean_text(row.get("newHotName"))
        items.append(
            HotItem(
                id=str(row.get("index") if row.get("index") is not None else len(items) + 1),
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=fmt_count(row.get("hotScore"), "热度"),
                summary=clip(desc, 90) if desc else None,
                content=desc or None,
                tag=badge if badge in BADGES else None,
                thin=not desc,
                thin_reason=None if desc else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class BaiduSource(Source):
    id = "baidu"
    name = "百度热搜"
    blurb = "百度实时热点"
    accent = "#315efb"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            BOARD_URL,
            referer="https://top.baidu.com/board?tab=realtime",
        )
        return parse_baidu(payload)


baidu = BaiduSource()
