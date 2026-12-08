"""Unit tests for the reproducible GEO audit toolkit (crawler audit, log parser, multi-run scorer)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_ai_crawlers as crawlers  # noqa: E402
import parse_ai_crawler_logs as logs  # noqa: E402
import run_geo_audit as geo  # noqa: E402


class TestRobotsCrawlerAudit(unittest.TestCase):
    SAMPLE_ROBOTS = """
    # Explicit AI rules override wildcard per RFC 9309
    User-agent: OAI-SearchBot
    Allow: /
    Disallow: /thank-you/

    User-agent: GPTBot
    Disallow: /

    User-agent: *
    Allow: /
    Disallow: /*utm_
    Sitemap: https://brand.example/sitemap.xml
    Sitemap: https://brand.example/md/sitemap.xml
    """

    def test_parses_explicit_ai_groups_and_utm_block(self):
        parsed = crawlers.parse_robots_txt(self.SAMPLE_ROBOTS)
        self.assertEqual(parsed["named_ai_bots"], ["GPTBot", "OAI-SearchBot"])
        self.assertTrue(parsed["utm_params_blocked"])
        self.assertEqual(len(parsed["sitemaps"]), 2)
        self.assertEqual(crawlers.evaluate_bot_root_access(parsed, "OAI-SearchBot"), "allow_public")
        self.assertEqual(crawlers.evaluate_bot_root_access(parsed, "GPTBot"), "disallow")
        self.assertEqual(crawlers.evaluate_bot_root_access(parsed, "PerplexityBot"), "allow_wildcard")

    def test_exact_18_documented_ai_bots(self):
        self.assertEqual(len(crawlers.ALL_AI_BOTS), 18)

    def test_rfc9309_dollar_anchor_wildcards_longest_match_and_allow_tiebreak(self):
        # Edge cases aligned with RFC 9309 §2.2.1-2.2.2 / google/robotstxt test vectors
        robots = """
        User-agent: GPTBot
        Disallow: /
        Allow: /$
        Allow: /docs/public/

        User-agent: ClaudeBot
        Disallow: /$
        Disallow: /*.pdf$
        Disallow: /blog
        Allow: /blog

        User-agent: OAI-SearchBot
        Disallow:

        User-agent: Diffbot
        Disallow: /

        User-agent: *
        Disallow: /private/
        Disallow: /*utm_
        """
        parsed = crawlers.parse_robots_txt(robots)
        # Allow: /$ (len 2) beats Disallow: / (len 1) on root, but /pricing is blocked
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "GPTBot", "/"), "allow_public")
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "GPTBot", "/pricing"), "disallow")
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "GPTBot", "/docs/public/guide"), "allow_public")
        # Disallow: /$ blocks root only; /about stays allowed; /*.pdf$ blocks PDFs only
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "ClaudeBot", "/"), "disallow")
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "ClaudeBot", "/about"), "allow_public")
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "ClaudeBot", "/files/deck.pdf"), "disallow")
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "ClaudeBot", "/files/deck.pdf?v=2"), "allow_public")
        # Equal-length tie: Allow: /blog beats Disallow: /blog
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "ClaudeBot", "/blog/post"), "allow_public")
        # Named group MUST NOT inherit '*' rules (empty Disallow allows /private/)
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "OAI-SearchBot", "/private/"), "allow_public")
        # Unlisted bot falls back to '*' and hits wildcard query block
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "PerplexityBot", "/pricing?utm_source=x"), "disallow")
        self.assertEqual(crawlers.evaluate_bot_access(parsed, "PerplexityBot", "/pricing"), "allow_wildcard")
        # Community ai.robots.txt bot detected separately from the 18 primary vendor bots
        self.assertEqual(parsed["community_ai_bots"], ["Diffbot"])


class TestServerLogParser(unittest.TestCase):
    def test_sample_nginx_log_classifies_bots_and_ignores_browsers(self):
        lines = (ROOT / "data" / "sample-access.log").read_text(encoding="utf-8").splitlines()
        summary = logs.summarize_logs(lines)
        self.assertEqual(summary["total_requests_parsed"], 10)
        self.assertEqual(summary["ai_crawler_requests"], 9)
        self.assertEqual(summary["by_category"]["ai_search"], 4)
        self.assertEqual(summary["by_category"]["live_user_fetch"], 2)
        self.assertEqual(summary["by_category"]["model_training"], 3)
        self.assertIn("403 /guides/knowledge-management", summary["blocked_or_missing_hits"]["GPTBot"])

    def test_cloudflare_ndjson_supported(self):
        ndjson = [
            json.dumps({
                "ClientRequestURI": "/pricing?utm_source=x",
                "EdgeResponseStatus": 200,
                "ClientRequestUserAgent": "Claude-SearchBot/1.0",
            }),
            json.dumps({
                "ClientRequestURI": "/blog",
                "EdgeResponseStatus": 200,
                "ClientRequestUserAgent": "Mozilla/5.0 Chrome/131.0",
            }),
        ]
        summary = logs.summarize_logs(ndjson)
        self.assertEqual(summary["ai_crawler_requests"], 1)
        self.assertEqual(summary["by_bot"], {"Claude-SearchBot": 1})
        self.assertEqual(summary["top_paths"], {"/pricing": 1})


class TestOpenAIResponseParsing(unittest.TestCase):
    def test_counts_real_searches_and_cited_urls(self):
        data = {
            "output": [
                {"type": "web_search_call", "action": {"type": "search", "query": "wiki aziendale"}},
                {"type": "web_search_call", "action": {"type": "open_page", "url": "https://a.example"}},
                {"type": "message", "content": [{"type": "output_text", "text": "Notion e Confluence.",
                    "annotations": [{"type": "url_citation", "url": "https://a.example"},
                                    {"type": "url_citation", "url": "https://a.example"},
                                    {"type": "url_citation", "url": "https://b.example"}]}]},
            ]
        }
        text, urls, searches = geo.parse_openai_response(data)
        self.assertEqual(text, "Notion e Confluence.")
        self.assertEqual(urls, ["https://a.example", "https://b.example"])
        self.assertEqual(searches, 1)

    def test_answer_from_memory_has_no_search(self):
        text, urls, searches = geo.parse_openai_response({"output_text": "Notion.", "output": [
            {"type": "message", "content": [{"type": "output_text", "text": "Notion.", "annotations": []}]}]})
        self.assertEqual((text, urls, searches), ("Notion.", [], 0))


class TestSecretRedaction(unittest.TestCase):
    def test_keys_are_hidden_but_ordinary_urls_are_not(self):
        fake = "sk-proj-" + "a1B2" * 10
        self.assertEqual(geo.redact_secrets(f"HTTP 401 for {fake}"), "HTTP 401 for [REDACTED]")
        url = "https://www.techradar.com/best/best-task-management-apps-of-year"
        self.assertEqual(geo.redact_secrets(url), url)


class TestGeoScorerMathInvariants(unittest.TestCase):
    CONFIG = {
        "target_brand": "Notion",
        "target_domain": "notion.so",
        "competitors": ["ClickUp", "Airtable", "Coda"],
        "queries": [
            {"id": "Q1", "intent": "wiki", "branded": False, "variants": ["wiki a", "wiki b"]},
            {"id": "Q2", "intent": "auto", "branded": False, "variants": ["auto a"]},
            {"id": "Q3", "intent": "brand", "branded": True, "variants": ["Notion reviews"]},
        ],
    }

    def test_branded_errors_never_corrupt_non_branded_visibility_or_gaps(self):
        records = [
            # Q1 variant a: Notion + ClickUp on Gemini; ClickUp only on Perplexity
            {"query_id": "Q1", "variant": "wiki a", "branded": False, "engine": "gemini", "run_index": 1,
             "status": "ok", "answer_text": "Notion and ClickUp are great.", "cited_urls": ["https://www.zapier.com/blog/wiki"]},
            {"query_id": "Q1", "variant": "wiki a", "branded": False, "engine": "perplexity", "run_index": 1,
             "status": "ok", "answer_text": "Try ClickUp.", "cited_urls": ["https://g2.com/categories/wiki"]},
            # Q1 variant b: Notion absent on both -> wording-sensitive intent!
            {"query_id": "Q1", "variant": "wiki b", "branded": False, "engine": "gemini", "run_index": 1,
             "status": "ok", "answer_text": "Airtable works well.", "cited_urls": []},
            {"query_id": "Q1", "variant": "wiki b", "branded": False, "engine": "perplexity", "run_index": 1,
             "status": "ok", "answer_text": "Coda is flexible.", "cited_urls": []},
            # Q2: completely absent across all engines
            {"query_id": "Q2", "variant": "auto a", "branded": False, "engine": "gemini", "run_index": 1,
             "status": "ok", "answer_text": "Use ClickUp.", "cited_urls": []},
            {"query_id": "Q2", "variant": "auto a", "branded": False, "engine": "perplexity", "run_index": 1,
             "status": "ok", "answer_text": "Use ClickUp.", "cited_urls": []},
            # Q3 (branded): Perplexity errors out — MUST NOT alter Perplexity non-branded denominator!
            {"query_id": "Q3", "variant": "Notion reviews", "branded": True, "engine": "perplexity", "run_index": 1,
             "status": "error", "answer_text": "", "cited_urls": []},
        ]
        summary = geo.score_audit(self.CONFIG, records)
        # Non-branded answered = 6 (3 Gemini, 3 Perplexity); Perplexity branded error tracked separately
        self.assertEqual(summary["non_branded_answered"], 6)
        self.assertEqual(summary["engine_breakdown"]["perplexity"]["non_branded_answered"], 3)
        self.assertEqual(summary["engine_breakdown"]["perplexity"]["branded_errors"], 1)
        self.assertEqual(summary["engine_breakdown"]["gemini"]["non_branded_visibility_pct"], 33.3)
        self.assertEqual(summary["engine_breakdown"]["perplexity"]["non_branded_visibility_pct"], 0.0)
        # Exact Share of Voice from integer mentions: ClickUp=4, Notion=1, Airtable=1, Coda=1 (total=7)
        self.assertEqual(summary["non_branded_total_mentions"], 7)
        sov = {row["brand"]: row["non_branded_mentions"] for row in summary["share_of_voice"]}
        self.assertEqual(sov, {"ClickUp": 4, "Notion": 1, "Airtable": 1, "Coda": 1})
        # Gap taxonomy: Q2 is all-engine gap; Q1 is engine-specific gap (NOT all-engine gap!)
        self.assertEqual([g["query_id"] for g in summary["all_engine_gaps"]], ["Q2"])
        self.assertEqual([g["query_id"] for g in summary["engine_specific_gaps"]], ["Q1"])
        self.assertEqual(summary["top_cited_domains"], {"zapier.com": 1, "g2.com": 1})


if __name__ == "__main__":
    unittest.main()
