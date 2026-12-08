from __future__ import annotations

import asyncio
import logging

import httpx

from hotlist.models import SourceResult
from hotlist.sources import SOURCES
from hotlist.sources.common import SourceError

logger = logging.getLogger("jinre")


def explain(exc: Exception) -> str:
    if isinstance(exc, httpx.TimeoutException):
        return "请求超时，这个来源已跳过。"
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code in (401, 403):
            return f"访问被拒绝（HTTP {code}），没有尝试绕过验证。"
        if code == 429:
            return "请求过于频繁（HTTP 429），这个来源已跳过。"
        return f"来源返回 HTTP {code}。"
    if isinstance(exc, httpx.RequestError):
        return "网络请求失败，这个来源已跳过。"
    return "抓取失败，这个来源已跳过。"


async def _run(source, client: httpx.AsyncClient) -> SourceResult:
    try:
        items = await source.fetch(client)
        kept = [item for item in items if item.title and item.url][:10]
        if not kept:
            raise SourceError("这次没有解析到条目。")
        ranked = [item.model_copy(update={"rank": index}) for index, item in enumerate(kept, 1)]
        return SourceResult(id=source.id, name=source.name, ok=True, items=ranked)
    except SourceError as exc:
        logger.info("%s skipped: %s", source.id, exc)
        return SourceResult(id=source.id, name=source.name, ok=False, error=str(exc)[:180])
    except httpx.HTTPStatusError as exc:
        logger.warning("%s HTTP %s", source.id, exc.response.status_code)
        return SourceResult(id=source.id, name=source.name, ok=False, error=explain(exc))
    except Exception as exc:
        logger.warning("%s failed: %s", source.id, type(exc).__name__)
        return SourceResult(id=source.id, name=source.name, ok=False, error=explain(exc))


async def crawl_sources(source_ids: list[str], client: httpx.AsyncClient, catalog=None) -> list[SourceResult]:
    catalog = SOURCES if catalog is None else catalog
    by_id = {source.id: source for source in catalog}
    selected = []
    seen: set[str] = set()
    for source_id in source_ids:
        if source_id in by_id and source_id not in seen:
            selected.append(by_id[source_id])
            seen.add(source_id)
    if not selected:
        return []
    # gather 保持勾选顺序。单个来源的失败已在 _run 里接住。
    results = await asyncio.gather(*(_run(source, client) for source in selected))
    return list(results)
