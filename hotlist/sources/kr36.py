from __future__ import annotations

import time

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, fmt_count, fmt_ts

HOT_URL = "https://gateway.36kr.com/api/mis/nav/home/nav/rank/hot"
THIN = "36氪热榜提供标题、作者、阅读量和时间，接口里没有正文。可以打开原文继续读。"


def parse_36kr(payload: dict) -> list[HotItem]:
    if not isinstance(payload, dict) or payload.get("code") not in (0, "0"):
        raise SourceError("36氪热榜没有返回数据。")
    rows = ((payload.get("data") or {}).get("hotRankList")) or []
    if not isinstance(rows, list):
        raise SourceError("36氪热榜格式无法识别。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        material = row.get("templateMaterial") or {}
        if not isinstance(material, dict):
            material = {}
        raw_id = material.get("itemId") or row.get("itemId")
        item_id = str(raw_id or "")
        title = clean_text(material.get("widgetTitle"))
        if not title or not item_id.isdigit():
            continue
        items.append(
            HotItem(
                id=item_id,
                rank=len(items) + 1,
                title=title,
                url=f"https://36kr.com/p/{item_id}",
                heat=fmt_count(material.get("statRead"), "阅读"),
                author=clean_text(material.get("authorName")) or None,
                time=fmt_ts(material.get("publishTime") or row.get("publishTime")),
                thin=True,
                thin_reason=THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class Kr36Source(Source):
    id = "kr36"
    name = "36氪"
    blurb = "36氪热榜"
    accent = "#2457d6"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            HOT_URL,
            referer="https://36kr.com/",
            origin="https://36kr.com",
            method="POST",
            json_body={
                "partner_id": "web",
                "timestamp": int(time.time() * 1000),
                "param": {"siteId": 1, "platformId": 2},
            },
        )
        return parse_36kr(payload)


kr36 = Kr36Source()
