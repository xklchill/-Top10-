from __future__ import annotations

from urllib.parse import quote

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, fmt_count, fmt_ts

WEB_URL = (
    "https://www.douyin.com/aweme/v1/web/hot/search/list/"
    "?device_platform=webapp&aid=6383&channel=channel_pc_web&detail_list=1&board_type=0"
)
IES_URL = "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/"
THIN = "抖音热点只有话题和热度，打开原文可看相关视频。"
BLOCKED = "抖音热点被拦截或没有返回条目。没有尝试绕过验证。"


def _rows(payload: object) -> list:
    if not isinstance(payload, dict):
        raise SourceError("抖音热点格式无法识别。")
    code = payload.get("status_code")
    if code not in (0, None, "0"):
        raise SourceError(BLOCKED)
    data = payload.get("data")
    if isinstance(data, dict) and isinstance(data.get("word_list"), list):
        return data["word_list"]
    rows = payload.get("word_list")
    if isinstance(rows, list):
        return rows
    raise SourceError("抖音热点格式无法识别。")


def parse_douyin(payload: object) -> list[HotItem]:
    rows = _rows(payload)
    if not rows:
        raise SourceError(BLOCKED)

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("word"))
        if not title:
            continue
        sentence_id = row.get("sentence_id")
        if sentence_id is not None and str(sentence_id).isdigit():
            item_id = str(sentence_id)
            url = f"https://www.douyin.com/hot/{item_id}"
        else:
            item_id = str(len(items) + 1)
            url = "https://www.douyin.com/search/" + quote(title)
        items.append(
            HotItem(
                id=item_id,
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=fmt_count(row.get("hot_value"), "热度"),
                time=fmt_ts(row.get("event_time")),
                thin=True,
                thin_reason=THIN,
            )
        )
        if len(items) >= 10:
            break
    if not items:
        raise SourceError(BLOCKED)
    return items


class DouyinSource(Source):
    id = "douyin"
    name = "抖音热点"
    blurb = "抖音热点榜"
    accent = "#fe2c55"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        # 网页热点经常被拦。再试一次公开热搜词接口，仍失败就只跳过抖音。
        refused: Exception | None = None
        for url, referer in (
            (WEB_URL, "https://www.douyin.com/"),
            (IES_URL, "https://www.iesdouyin.com/"),
        ):
            try:
                payload = await request_json(client, url, referer=referer)
                return parse_douyin(payload)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in (401, 403, 429):
                    raise
                refused = exc
            except SourceError as exc:
                if str(exc) == "返回内容不是 JSON。":
                    refused = SourceError(BLOCKED)
                else:
                    refused = exc
        if isinstance(refused, httpx.HTTPStatusError):
            raise refused
        if isinstance(refused, SourceError):
            raise refused
        raise SourceError(BLOCKED)


douyin = DouyinSource()
