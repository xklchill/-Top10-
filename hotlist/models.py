from __future__ import annotations

from pydantic import BaseModel, Field


class HotItem(BaseModel):
    id: str
    rank: int
    title: str
    url: str
    heat: str | None = None
    summary: str | None = None
    content: str | None = None
    category: str | None = None
    author: str | None = None
    tag: str | None = None
    time: str | None = None
    discuss_url: str | None = None
    thin: bool = False
    thin_reason: str | None = None


class SourceInfo(BaseModel):
    id: str
    name: str
    blurb: str
    accent: str


class SourceResult(BaseModel):
    id: str
    name: str
    ok: bool
    error: str | None = None
    items: list[HotItem] = Field(default_factory=list)


class CrawlResponse(BaseModel):
    crawled_at: str
    results: list[SourceResult]


class CrawlRequest(BaseModel):
    source_ids: list[str] = Field(default_factory=list)


class DetailResult(BaseModel):
    ok: bool
    summary: str | None = None
    content: str | None = None
    author: str | None = None
    time: str | None = None
    error: str | None = None
