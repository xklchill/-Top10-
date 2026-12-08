from __future__ import annotations

import logging
import re
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from hotlist.crawl import crawl_sources, explain
from hotlist.models import CrawlRequest, CrawlResponse, DetailResult, SourceInfo
from hotlist.sources import BY_ID, SOURCES
from hotlist.sources.common import SourceError, open_client
from hotlist.util import now_cn_iso

logger = logging.getLogger("jinre")
ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
ITEM_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")

app = FastAPI(title="今热", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path == "/" or request.url.path.startswith("/static/") or request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sources", response_model=list[SourceInfo])
async def list_sources() -> list[SourceInfo]:
    return [
        SourceInfo(id=source.id, name=source.name, blurb=source.blurb, accent=source.accent)
        for source in SOURCES
    ]


@app.post("/api/crawl", response_model=CrawlResponse)
async def crawl(body: CrawlRequest) -> CrawlResponse:
    async with open_client() as client:
        results = await crawl_sources(body.source_ids, client)
    return CrawlResponse(crawled_at=now_cn_iso(), results=results)


@app.get("/api/detail", response_model=DetailResult)
async def read_detail(source: str, item_id: str = Query(alias="id")) -> DetailResult:
    found = BY_ID.get(source)
    if found is None:
        raise HTTPException(status_code=404, detail="未知来源")
    if ITEM_ID.fullmatch(item_id) is None:
        raise HTTPException(status_code=400, detail="条目编号不合法")
    try:
        async with open_client() as client:
            return await found.enrich(client, item_id)
    except SourceError as exc:
        return DetailResult(ok=False, error=str(exc))
    except httpx.HTTPError as exc:
        logger.warning("detail %s %s", source, type(exc).__name__)
        return DetailResult(ok=False, error=explain(exc))
    except Exception:
        logger.warning("detail %s failed", source, exc_info=True)
        return DetailResult(ok=False, error="正文暂时没有取到。")
