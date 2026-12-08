from __future__ import annotations

from urllib.parse import quote

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, fmt_count, fmt_ts

# 公开热搜接口，不带登录态。403 时直接失败，不走访客验证码。
HOT_BAND_URL = "https://weibo.com/ajax/statuses/hot_band"
BADGES = {"新", "热", "沸", "爆", "暖"}

THIN = "微博热搜只提供话题、热度和搜索链接，没有独立摘要。"


def parse_weibo(payload: dict) -> list[HotItem]:
    if not isinstance(payload, dict) or payload.get("ok") != 1:
        raise SourceError("微博没有返回热搜数据。")
    rows = (payload.get("data") or {}).get("band_list") or []
    if not isinstance(rows, list):
        raise SourceError("微博热搜格式无法识别。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("word") or row.get("note"))
        if not title:
            continue
        scheme = clean_text(row.get("word_scheme")) or title
        label = clean_text(row.get("label_name"))
        tag = label if label in BADGES else None
        category = clean_text(row.get("category")) or None
        if category == label:
            category = None
        items.append(
            HotItem(
                id=str(row.get("realpos") or len(items) + 1),
                rank=len(items) + 1,
                title=title,
                url=f"https://s.weibo.com/weibo?q={quote(scheme)}",
                heat=fmt_count(row.get("num"), "热度"),
                category=category,
                tag=tag,
                time=fmt_ts(row.get("onboard_time")),
                thin=True,
                thin_reason=THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class WeiboSource(Source):
    id = "weibo"
    name = "微博热搜"
    blurb = "微博实时热搜"
    accent = "#d52b1e"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            HOT_BAND_URL,
            referer="https://weibo.com/",
        )
        return parse_weibo(payload)


weibo = WeiboSource()
