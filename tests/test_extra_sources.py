import unittest

from hotlist.sources import SOURCES
from hotlist.sources.common import SourceError
from hotlist.sources.douban import parse_douban
from hotlist.sources.douyin import parse_douyin
from hotlist.sources.hupu import parse_hupu
from hotlist.sources.ithome import article_url, parse_ithome
from hotlist.sources.juejin import parse_juejin
from hotlist.sources.lobsters import parse_lobsters
from hotlist.sources.producthunt import parse_producthunt
from hotlist.sources.reddit import parse_reddit
from hotlist.sources.sspai import parse_sspai
from hotlist.sources.tieba import parse_tieba
from hotlist.sources.toutiao import parse_toutiao
from hotlist.util import fmt_iso


HUPU_HTML = """
<div class="list-item">
  <div class="t-info">
    <a class="false" href="/644500055.html"><span class="t-title">步行街热帖标题</span></a>
    <span class="t-lights">39亮</span>
    <span class="t-replies">106回复</span>
  </div>
</div>
<div class="list-item">
  <div class="t-info"><a href="/sports">综合体育</a></div>
</div>
"""

PRODUCT_HUNT_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>tag:www.producthunt.com,2005:Post/1344231</id>
    <published>2026-12-04T20:19:53-08:00</published>
    <link rel="alternate" type="text/html" href="https://www.producthunt.com/products/freebuff-2"/>
    <title>Buffy by Freebuff</title>
    <content type="html">&lt;p&gt;A free assistant.&lt;/p&gt;&lt;p&gt;Discussion | Link&lt;/p&gt;</content>
    <author><name>Ada</name></author>
  </entry>
</feed>
"""


class ExtraSourceTests(unittest.TestCase):
    def test_registry_lists_new_sources(self):
        ids = [source.id for source in SOURCES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(
            ids[-11:],
            [
                "toutiao",
                "douyin",
                "hupu",
                "tieba",
                "ithome",
                "sspai",
                "juejin",
                "douban",
                "reddit",
                "producthunt",
                "lobsters",
            ],
        )

    def test_fmt_iso_converts_to_shanghai(self):
        self.assertEqual(fmt_iso("2026-12-07T20:30:20.993"), "2026-12-07 20:30")
        self.assertEqual(fmt_iso("2026-12-07T09:58:54.507-06:00"), "2026-12-07 23:58")

    def test_toutiao_uses_topic_url(self):
        items = parse_toutiao(
            {
                "data": [
                    {
                        "ClusterIdStr": "7716771351583490074",
                        "Title": "热榜标题",
                        "HotValue": "15000",
                        "Label": "热",
                        "Url": "https://www.toutiao.com/trending/7716771351583490074/?log_pb=1",
                    }
                ]
            }
        )
        self.assertEqual(items[0].url, "https://www.toutiao.com/trending/7716771351583490074/")
        self.assertEqual(items[0].tag, "热")
        self.assertEqual(items[0].heat, "1.5万热度")
        self.assertTrue(items[0].thin)

    def test_douyin_web_and_plain_word_list(self):
        web = parse_douyin(
            {
                "status_code": 0,
                "data": {
                    "word_list": [
                        {"word": "热点话题", "sentence_id": "2787292", "hot_value": 1200, "event_time": 1796652813}
                    ]
                },
            }
        )
        self.assertEqual(web[0].url, "https://www.douyin.com/hot/2787292")
        self.assertEqual(web[0].id, "2787292")

        plain = parse_douyin({"status_code": 0, "word_list": [{"word": "只有热搜词", "hot_value": 3}]})
        self.assertTrue(plain[0].url.startswith("https://www.douyin.com/search/"))
        self.assertIn("%", plain[0].url)

        with self.assertRaises(SourceError):
            parse_douyin({"status_code": 0, "data": {"word_list": []}})

    def test_hupu_keeps_posts_only(self):
        items = parse_hupu(HUPU_HTML)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].url, "https://bbs.hupu.com/644500055.html")
        self.assertEqual(items[0].heat, "39亮 · 106回复")
        with self.assertRaises(SourceError):
            parse_hupu("<html><title>blocked</title></html>")

    def test_tieba_unescapes_url_and_keeps_desc(self):
        items = parse_tieba(
            {
                "data": {
                    "bang_topic": {
                        "topic_list": [
                            {
                                "topic_id": 28373421,
                                "topic_name": "热议话题",
                                "topic_desc": "一段说明",
                                "discuss_num": 1810710,
                                "create_time": 1796697098,
                                "topic_url": "https://tieba.baidu.com/hottopic/browse/hottopic?topic_id=28373421&amp;topic_name=x",
                            }
                        ]
                    }
                }
            }
        )
        self.assertIn("&topic_name=x", items[0].url)
        self.assertNotIn("&amp;", items[0].url)
        self.assertEqual(items[0].summary, "一段说明")
        self.assertFalse(items[0].thin)

    def test_ithome_rank_url(self):
        self.assertEqual(article_url(1038272), "https://www.ithome.com/0/1038/272.htm")
        items = parse_ithome(
            {
                "channel48rank": [
                    {
                        "newsid": 1038272,
                        "title": "热榜新闻",
                        "description": "摘要正文",
                        "hitcount": 18776,
                        "postdate": "2026-12-07T20:30:20.993",
                    }
                ]
            }
        )
        self.assertEqual(items[0].url, "https://www.ithome.com/0/1038/272.htm")
        self.assertEqual(items[0].time, "2026-12-07 20:30")
        self.assertIn("摘要正文", items[0].content)

    def test_sspai_and_juejin(self):
        sspai = parse_sspai(
            {
                "error": 0,
                "data": [
                    {
                        "id": 120038,
                        "title": "热门文章",
                        "summary": "摘要",
                        "like_count": 12,
                        "released_time": 1796380745,
                        "author": {"nickname": "作者"},
                    }
                ],
            }
        )
        self.assertEqual(sspai[0].url, "https://sspai.com/post/120038")
        self.assertEqual(sspai[0].author, "作者")

        with self.assertRaises(SourceError):
            parse_juejin({"err_no": 2, "err_msg": "请求路由不存在", "data": ""})
        juejin = parse_juejin(
            {
                "err_no": 0,
                "data": [
                    {
                        "content": {"content_id": "7716008835849732122", "title": "热文", "brief": ""},
                        "content_counter": {"view": 2072},
                        "author": {"name": "作者"},
                    }
                ],
            }
        )
        self.assertEqual(juejin[0].url, "https://juejin.cn/post/7716008835849732122")
        self.assertTrue(juejin[0].thin)
        self.assertEqual(juejin[0].author, "作者")

    def test_douban_skips_bad_urls(self):
        items = parse_douban(
            {
                "subjects": [
                    {"id": "37168181", "title": "峡湾", "rate": "8.0", "url": "https://movie.douban.com/subject/37168181/"},
                    {"id": "1", "title": "坏链接", "url": "javascript:alert(1)"},
                ]
            }
        )
        self.assertEqual([item.title for item in items], ["峡湾"])
        self.assertEqual(items[0].heat, "8.0 分")
        self.assertTrue(items[0].url.startswith("https://movie.douban.com/subject/"))

    def test_reddit_separates_external_and_self_posts(self):
        items = parse_reddit(
            {
                "data": {
                    "children": [
                        {
                            "data": {
                                "id": "abc",
                                "title": "A link",
                                "permalink": "/r/popular/comments/abc/a_link/",
                                "url": "https://example.com/a",
                                "score": 10,
                                "num_comments": 2,
                                "author": "ada",
                                "subreddit": "news",
                                "created_utc": 1796600000,
                                "selftext": "",
                            }
                        },
                        {
                            "data": {
                                "id": "def",
                                "title": "Ask",
                                "permalink": "/r/popular/comments/def/ask/",
                                "url": "https://www.reddit.com/r/popular/comments/def/ask/",
                                "selftext": "hello body",
                                "score": 3,
                                "author": "bea",
                            }
                        },
                    ]
                }
            }
        )
        self.assertEqual(items[0].url, "https://example.com/a")
        self.assertEqual(items[0].discuss_url, "https://www.reddit.com/r/popular/comments/abc/a_link/")
        self.assertTrue(items[0].thin)
        self.assertEqual(items[1].url, "https://www.reddit.com/r/popular/comments/def/ask/")
        self.assertIsNone(items[1].discuss_url)
        self.assertIn("hello body", items[1].content)
        self.assertFalse(items[1].thin)

    def test_producthunt_feed_drops_link_noise(self):
        items = parse_producthunt(PRODUCT_HUNT_FEED)
        self.assertEqual(items[0].title, "Buffy by Freebuff")
        self.assertEqual(items[0].url, "https://www.producthunt.com/products/freebuff-2")
        self.assertEqual(items[0].author, "Ada")
        self.assertIn("free assistant", items[0].summary.lower())
        self.assertNotIn("Discussion", items[0].summary)
        with self.assertRaises(SourceError):
            parse_producthunt(
                '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Not Found</title></feed>'
            )

    def test_lobsters_uses_comments_when_story_has_no_url(self):
        items = parse_lobsters(
            [
                {
                    "short_id": "kffzv8",
                    "title": "A story",
                    "url": "",
                    "comments_url": "https://lobste.rs/s/kffzv8",
                    "score": 27,
                    "comment_count": 21,
                    "description_plain": "",
                    "submitter_user": "ada",
                    "tags": ["programming"],
                    "created_at": "2026-12-07T09:58:54.507-06:00",
                }
            ]
        )
        self.assertEqual(items[0].url, "https://lobste.rs/s/kffzv8")
        self.assertIsNone(items[0].discuss_url)
        self.assertEqual(items[0].category, "programming")
        self.assertEqual(items[0].time, "2026-12-07 23:58")
        self.assertTrue(items[0].thin)


if __name__ == "__main__":
    unittest.main()
