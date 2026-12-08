import unittest

import httpx

from hotlist.crawl import crawl_sources, explain
from hotlist.models import HotItem
from hotlist.sources.baidu import parse_baidu
from hotlist.sources.github_trending import parse_github_trending
from hotlist.sources.hackernews import parse_hn_item
from hotlist.sources.thepaper import parse_thepaper_detail
from hotlist.sources.weibo import parse_weibo
from hotlist.sources.zhihu import parse_zhihu
from hotlist.util import fmt_count, html_to_text


class ParseTests(unittest.TestCase):
    def test_fmt_count(self):
        self.assertEqual(fmt_count(1109000, "热度"), "110.9万热度")
        self.assertEqual(fmt_count("7809237", "热度"), "780.9万热度")
        self.assertEqual(fmt_count(42, "回复"), "42 回复")
        self.assertIsNone(fmt_count(None, "热度"))

    def test_html_to_text_strips_script(self):
        text = html_to_text("<p>第一段</p><script>alert(1)</script><p>第二段</p>")
        self.assertIn("第一段", text)
        self.assertIn("第二段", text)
        self.assertNotIn("alert", text)

    def test_weibo_builds_search_link(self):
        items = parse_weibo({
            "ok": 1,
            "data": {
                "band_list": [
                    {
                        "word": "热搜例子",
                        "note": "热搜例子",
                        "num": 12000,
                        "category": "社会",
                        "label_name": "新",
                        "realpos": 1,
                        "onboard_time": 1796647160,
                    }
                ]
            },
        })
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0].url.startswith("https://s.weibo.com/weibo?q="))
        self.assertEqual(items[0].category, "社会")
        self.assertEqual(items[0].tag, "新")
        self.assertTrue(items[0].thin)
        self.assertIn("没有独立摘要", items[0].thin_reason)

    def test_baidu_pc_and_nested_and_rejects_javascript(self):
        pc = parse_baidu({
            "success": True,
            "data": {
                "cards": [{
                    "content": [
                        {
                            "word": "有摘要的热点",
                            "desc": "这是一段摘要。",
                            "hotScore": "15000",
                            "url": "https://www.baidu.com/s?wd=a",
                            "newHotName": "热",
                            "index": 0,
                        },
                        {"word": "坏链接", "url": "javascript:alert(1)"},
                    ]
                }]
            },
        })
        self.assertEqual([item.title for item in pc], ["有摘要的热点"])
        self.assertEqual(pc[0].tag, "热")
        self.assertFalse(pc[0].thin)

        nested = parse_baidu({
            "success": True,
            "data": {
                "cards": [{
                    "content": [{
                        "content": [
                            {"word": "里层", "url": "https://www.baidu.com/s?wd=b", "index": 1}
                        ]
                    }]
                }]
            },
        })
        self.assertEqual(nested[0].title, "里层")
        self.assertTrue(nested[0].thin)

    def test_zhihu_uses_public_question_url(self):
        items = parse_zhihu({
            "data": [{
                "detail_text": "10 万热度",
                "target": {
                    "id": 123,
                    "title": "一个问题",
                    "url": "https://api.zhihu.com/questions/123",
                    "type": "question",
                    "excerpt": "摘要内容",
                    "created": 1796600000,
                    "author": {"name": "用户"},
                },
            }]
        })
        self.assertEqual(items[0].url, "https://www.zhihu.com/question/123")
        self.assertNotIn("api.zhihu.com", items[0].url)
        self.assertIsNone(items[0].author)
        self.assertEqual(items[0].heat, "10 万热度")

    def test_github_keeps_order_and_marks_sponsor(self):
        html = """
        <article class="Box-row">
          <h2><a href="/octo/hello">octo / hello</a></h2>
          <p>A friendly repo.</p>
          <span itemprop="programmingLanguage">Python</span>
          <a href="/octo/hello/stargazers">1,234</a>
          <span>12 stars today</span>
        </article>
        <article class="Box-row">
          <span>Sponsor</span>
          <h2><a href="/ads/widget">ads / widget</a></h2>
          <p>Paid placement.</p>
          <span itemprop="programmingLanguage">Go</span>
          <span>3 stars today</span>
        </article>
        <article class="Box-row">
          <h2><a href="/login">ignore</a></h2>
        </article>
        """
        items = parse_github_trending(html)
        self.assertEqual([item.title for item in items], ["octo/hello", "ads/widget"])
        self.assertEqual(items[0].category, "Python")
        self.assertEqual(items[0].heat, "今日 12 star")
        self.assertIsNone(items[0].tag)
        self.assertEqual(items[1].tag, "赞助")
        self.assertTrue(items[0].url.startswith("https://github.com/"))

    def test_hn_self_post_and_external_link(self):
        ask = parse_hn_item({
            "id": 1,
            "title": "Ask HN: hello",
            "text": "<p>body</p>",
            "score": 10,
            "descendants": 2,
            "time": 1796600000,
            "by": "ada",
        })
        self.assertEqual(ask.url, "https://news.ycombinator.com/item?id=1")
        self.assertIsNone(ask.discuss_url)
        self.assertIn("body", ask.content)
        self.assertEqual(ask.category, "Ask HN")
        self.assertFalse(ask.thin)

        link = parse_hn_item({"id": 2, "title": "A link", "url": "https://example.com/a", "score": 3})
        self.assertEqual(link.url, "https://example.com/a")
        self.assertEqual(link.discuss_url, "https://news.ycombinator.com/item?id=2")
        self.assertTrue(link.thin)

    def test_thepaper_detail_strips_html(self):
        detail = parse_thepaper_detail({
            "data": {
                "contentDetail": {
                    "summary": "短摘要",
                    "content": "<p>第一段</p><script>alert(1)</script><p>第二段</p>",
                    "author": "新华社",
                    "pubTime": "2026-12-07 14:09",
                }
            }
        })
        self.assertTrue(detail.ok)
        self.assertEqual(detail.author, "新华社")
        self.assertIn("第一段", detail.content)
        self.assertIn("第二段", detail.content)
        self.assertNotIn("alert", detail.content)

    def test_explain_hides_response_body(self):
        request = httpx.Request("GET", "https://example.com/private")
        response = httpx.Response(403, request=request, text="secret-body-token")
        exc = httpx.HTTPStatusError("boom", request=request, response=response)
        message = explain(exc)
        self.assertIn("403", message)
        self.assertNotIn("secret-body-token", message)
        self.assertNotIn("example.com", message)


class _FakeSource:
    def __init__(self, source_id, name, action):
        self.id = source_id
        self.name = name
        self.action = action

    async def fetch(self, client):
        return await self.action(client)


class CrawlTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_source_failing_does_not_sink_the_other(self):
        async def ok(_client):
            return [HotItem(id="1", rank=9, title="标题", url="https://example.com/a")]

        async def boom(_client):
            raise RuntimeError("secret-token-should-not-leak")

        catalog = [
            _FakeSource("ok", "好来源", ok),
            _FakeSource("bad", "坏来源", boom),
        ]
        results = await crawl_sources(["bad", "missing", "ok", "bad"], client=None, catalog=catalog)
        self.assertEqual([item.id for item in results], ["bad", "ok"])
        self.assertFalse(results[0].ok)
        self.assertNotIn("secret-token", results[0].error)
        self.assertTrue(results[1].ok)
        self.assertEqual(results[1].items[0].rank, 1)

    async def test_empty_selection(self):
        self.assertEqual(await crawl_sources([], client=None, catalog=[]), [])


if __name__ == "__main__":
    unittest.main()
