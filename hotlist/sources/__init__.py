from hotlist.sources.baidu import baidu
from hotlist.sources.bilibili import bilibili
from hotlist.sources.douban import douban
from hotlist.sources.douyin import douyin
from hotlist.sources.github_trending import github
from hotlist.sources.hackernews import hackernews
from hotlist.sources.hupu import hupu
from hotlist.sources.ithome import ithome
from hotlist.sources.juejin import juejin
from hotlist.sources.kr36 import kr36
from hotlist.sources.lobsters import lobsters
from hotlist.sources.producthunt import producthunt
from hotlist.sources.reddit import reddit
from hotlist.sources.sspai import sspai
from hotlist.sources.thepaper import thepaper
from hotlist.sources.tieba import tieba
from hotlist.sources.toutiao import toutiao
from hotlist.sources.v2ex import v2ex
from hotlist.sources.weibo import weibo
from hotlist.sources.zhihu import zhihu

SOURCES = [
    weibo,
    zhihu,
    baidu,
    bilibili,
    thepaper,
    kr36,
    v2ex,
    github,
    hackernews,
    toutiao,
    douyin,
    hupu,
    tieba,
    ithome,
    sspai,
    juejin,
    douban,
    reddit,
    producthunt,
    lobsters,
]
BY_ID = {source.id: source for source in SOURCES}
