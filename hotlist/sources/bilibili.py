from __future__ import annotations

import re

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_ts, html_to_text

POPULAR_URL = "https://api.bilibili.com/x/web-interface/popular?ps=20&pn=1"
BVID = re.compile(r"^BV[0-9A-Za-z]+$")
THIN = "哔哩哔哩热门列表只给了标题和视频链接，没有简介。"


def parse_bilibili(payload: dict) -> list[HotItem]:
    if not isinstance(payload, dict) or payload.get("code") != 0:
        raise SourceError("哔哩哔哩没有返回热门数据。")
    rows = ((payload.get("data") or {}).get("list")) or []
    if not isinstance(rows, list):
        raise SourceError("哔哩哔哩热门格式无法识别。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        bvid = str(row.get("bvid") or "")
        title = clean_text(row.get("title"))
        if not title or not BVID.match(bvid):
            continue
        desc = html_to_text(row.get("desc") or "")
        desc = clean_text(desc) if "\n" not in desc else desc.strip()
        owner = clean_text((row.get("owner") or {}).get("name")) or None
        stat = row.get("stat") or {}
        items.append(
            HotItem(
                id=bvid,
                rank=len(items) + 1,
                title=title,
                url=f"https://www.bilibili.com/video/{bvid}",
                heat=fmt_count(stat.get("view"), "播放"),
                summary=clip(desc.replace("\n", " "), 90) if desc else None,
                content=clip(desc, 1500) if desc else None,
                category=clean_text(row.get("tname")) or None,
                author=owner,
                time=fmt_ts(row.get("pubdate")),
                thin=not desc,
                thin_reason=None if desc else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class BilibiliSource(Source):
    id = "bilibili"
    name = "哔哩哔哩热门"
    blurb = "哔哩哔哩全站热门"
    accent = "#fb7299"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            POPULAR_URL,
            referer="https://www.bilibili.com/v/popular/all",
        )
        return parse_bilibili(payload)


bilibili = BilibiliSource()
