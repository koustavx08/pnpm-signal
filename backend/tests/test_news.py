from signal_core.models import Tier
from signal_core.newsfeed import parse_rss, tier_for

GN = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Infosys net profit rises 9% in the quarter - Reuters</title><link>https://news.google.com/x</link>
<pubDate>Mon, 01 Jan 2099 10:00:00 GMT</pubDate><source url="https://www.reuters.com">Reuters</source></item>
<item><title>x</title><link>https://a</link></item></channel></rss>"""


def test_tiers_come_from_publisher_domain():
    assert tier_for("rbi.org.in") == Tier.EXCHANGE and tier_for("www.reuters.com") == Tier.MAJOR_NEWS
    assert tier_for("sg.finance.yahoo.com") == Tier.AGGREGATOR and tier_for("x.com") == Tier.SOCIAL
    assert tier_for("evil-reuters.com.example.net") == Tier.UNKNOWN


def test_google_news_item_parsed_with_real_publisher():
    it = parse_rss(GN, "news.google.com")
    assert len(it) == 1 and it[0].source == "reuters.com" and it[0].tier == 2 and it[0].title.endswith("9% in the quarter")


def test_xml_entity_bombs_refused():
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><rss><channel><item><title>&a;&a;&a;&a;&a;&a;&a;&a;</title></item></channel></rss>'  # noqa: E501
    assert parse_rss(bomb, "x.com") == []


def test_quote_pages_are_skipped_and_mojibake_repaired():
    from signal_core.newsfeed import _clean

    xml = b"""<?xml version="1.0"?><rss><channel><item><title>HDFC Bank Ltd Share/Stock Price Live Today</title><link>https://a.com/1</link></item></channel></rss>"""
    assert parse_rss(xml, "moneycontrol.com") == []
    assert _clean("Normal title with café") == "Normal title with café"
