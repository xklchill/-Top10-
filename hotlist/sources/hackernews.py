from __future__ import annotations

import asyncio

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import APP_UA, Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_ts, html_to_text, http_url

TOP_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{item_id}.json"
THIN = "这条 Hacker News 没有正文，只有标题和链接。讨论在原文页。"


def parse_hn_item(raw: dict) -> HotItem | None:
    if not isinstance(raw, dict) or raw.get("deleted") or raw.get("dead"):
        return None
    title = clean_text(raw.get("title"))
    item_id = raw.get("id")
    if not title or item_id is None:
        return None
    discussion = f"https://news.ycombinator.com/item?id={item_id}"
    external = http_url(raw.get("url"))
    text = html_to_text(raw.get("text") or "").strip()
    heat_bits: list[str] = []
    if isinstance(raw.get("score"), int):
        heat_bits.append(f"{raw['score']} 分")
    if isinstance(raw.get("descendants"), int):
        heat_bits.append(f"{raw['descendants']} 评论")
    lowered = title.lower()
    if lowered.startswith("ask hn"):
        category = "Ask HN"
    elif lowered.startswith("show hn"):
        category = "Show HN"
    else:
        category = None
    return HotItem(
        id=str(item_id),
        rank=0,
        title=title,
        url=external or discussion,
        discuss_url=discussion if external else None,
        heat=" · ".join(heat_bits) or None,
        summary=clip(text.replace("\n", " "), 90) if text else None,
        content=clip(text, 2500) if text else None,
        category=category,
        author=clean_text(raw.get("by")) or None,
        time=fmt_ts(raw.get("time")),
        thin=not text,
        thin_reason=None if text else THIN,
    )


class HackerNewsSource(Source):
    id = "hackernews"
    name = "Hacker News"
    blurb = "Hacker News 头条"
    accent = "#ff6600"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        ids = await request_json(client, TOP_URL, user_agent=APP_UA)
        if not isinstance(ids, list) or not ids:
            raise SourceError("Hacker News 没有返回头条。")
        # 多取几条，跳过已删除的，最后仍只留 10 条。并发限制为 5。
        wanted = [item_id for item_id in ids[:16] if isinstance(item_id, int)]
        semaphore = asyncio.Semaphore(5)

        async def one(item_id: int) -> HotItem | None:
            async with semaphore:
                payload = await request_json(
                    client,
                    ITEM_URL.format(item_id=item_id),
                    user_agent=APP_UA,
                )
            return parse_hn_item(payload)

        parsed = await asyncio.gather(*(one(item_id) for item_id in wanted))
        items = [item for item in parsed if item is not None][:10]
        for index, item in enumerate(items, 1):
            item.rank = index
        return items


hackernews = HackerNewsSource()
