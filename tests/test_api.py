import unittest

import httpx

from hotlist.main import app


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_sources_index_and_detail_guards(self):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            sources = await client.get("/api/sources")
            self.assertEqual(sources.status_code, 200)
            self.assertEqual(sources.headers["cache-control"], "no-store")
            ids = [item["id"] for item in sources.json()]
            self.assertIn("hackernews", ids)
            self.assertIn("weibo", ids)
            for source_id in (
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
            ):
                self.assertIn(source_id, ids)

            page = await client.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertIn("今热", page.text)

            empty = await client.post("/api/crawl", json={"source_ids": []})
            self.assertEqual(empty.status_code, 200)
            self.assertEqual(empty.json()["results"], [])
            self.assertEqual(empty.headers["cache-control"], "no-store")

            bad_id = await client.get("/api/detail", params={"source": "thepaper", "id": "../etc/passwd"})
            self.assertEqual(bad_id.status_code, 400)

            unknown = await client.get("/api/detail", params={"source": "nope", "id": "1"})
            self.assertEqual(unknown.status_code, 404)

            weibo = await client.get("/api/detail", params={"source": "weibo", "id": "1"})
            self.assertEqual(weibo.status_code, 200)
            self.assertTrue(weibo.json()["ok"])

            short = await client.get("/api/detail", params={"source": "thepaper", "id": "12"})
            self.assertEqual(short.status_code, 200)
            self.assertFalse(short.json()["ok"])


if __name__ == "__main__":
    unittest.main()
