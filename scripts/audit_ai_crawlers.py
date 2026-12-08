"""Live RFC 9309 robots.txt & /llms.txt AI Crawler Governance Auditor.

Fetches public /robots.txt and /llms.txt over HTTPS for one or more domains,
evaluates explicit named AI bot groups vs wildcard (*) fallback per RFC 9309,
checks campaign-parameter crawl-budget exclusions (utm_/gclid/fbclid), counts
sitemaps, and writes both a normalized CSV benchmark and raw timestamped JSON.

Pure Python standard library (zero external dependencies).

Usage:
    python scripts/audit_ai_crawlers.py
    python scripts/audit_ai_crawlers.py --domains asana.com,notion.so,clickup.com,airtable.com,coda.io \
        --csv case-studies/saas-ai-crawler-benchmark.csv --json data/crawler-audit-raw.json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

AI_BOTS = {
    "ai_search": (
        "OAI-SearchBot",
        "Claude-SearchBot",
        "PerplexityBot",
        "DuckAssistBot",
        "Google-CloudVertexBot",
    ),
    "live_user_fetch": (
        "ChatGPT-User",
        "Claude-User",
        "Perplexity-User",
        "Meta-ExternalFetcher",
        "MistralAI-User",
    ),
    "model_training": (
        "GPTBot",
        "ClaudeBot",
        "Google-Extended",
        "Applebot-Extended",
        "Meta-ExternalAgent",
        "Amazonbot",
        "Bytespider",
        "CCBot",
    ),
}
ALL_AI_BOTS = tuple(bot for group in AI_BOTS.values() for bot in group)
ALL_AI_BOTS_LOWER = {bot.lower(): bot for bot in ALL_AI_BOTS}

# Extended community-tracked AI crawlers cross-referenced against
# https://github.com/ai-robots-txt/ai.robots.txt (kept separate from the
# 18 primary vendor-documented bots above so benchmark counts stay stable).
COMMUNITY_AI_BOTS = (
    "AI2Bot",
    "cohere-ai",
    "Diffbot",
    "FacebookBot",
    "iaskspider/2.0",
    "Omgilibot",
    "PetalBot",
    "Timpibot",
    "Webzio-Extended",
    "YouBot",
)
COMMUNITY_AI_BOTS_LOWER = {bot.lower(): bot for bot in COMMUNITY_AI_BOTS}

DEFAULT_BRANDS = [
    ("Asana", "asana.com"),
    ("Notion", "notion.so"),
    ("ClickUp", "clickup.com"),
    ("Airtable", "airtable.com"),
    ("Coda", "coda.io"),
]

USER_AGENT = "AIVisibilityAudit-CrawlerBench/1.0 (+https://github.com/errer441122/ai-visibility-audit-geo)"


def parse_robots_txt(text: str) -> dict:
    """Parse robots.txt into user-agent groups, sitemaps, and rule metrics (RFC 9309)."""
    groups: dict[str, list[tuple[str, str]]] = {}
    current_agents: list[str] = []
    seen_rule_in_block = False
    sitemaps: list[str] = []
    rule_count = 0

    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, value = (part.strip() for part in line.split(":", 1))
        key = field.lower()
        if key == "user-agent":
            agent = value.lower()
            if seen_rule_in_block:
                current_agents = [agent]
                seen_rule_in_block = False
            else:
                current_agents.append(agent)
            groups.setdefault(agent, [])
        elif key in ("allow", "disallow"):
            rule_count += 1
            seen_rule_in_block = True
            for agent in current_agents:
                groups.setdefault(agent, []).append((key, value))
        elif key == "sitemap" and value:
            sitemaps.append(value)

    named_ai_bots = sorted(
        {ALL_AI_BOTS_LOWER[a] for a in groups if a in ALL_AI_BOTS_LOWER}
    )
    community_ai_bots = sorted(
        {COMMUNITY_AI_BOTS_LOWER[a] for a in groups if a in COMMUNITY_AI_BOTS_LOWER}
    )
    utm_blocked = any(
        directive == "disallow" and re.search(r"utm_|gclid|fbclid", path, re.I)
        for rules in groups.values()
        for directive, path in rules
    )
    return {
        "groups": groups,
        "rule_count": rule_count,
        "sitemaps": sorted(set(sitemaps)),
        "named_ai_bots": named_ai_bots,
        "community_ai_bots": community_ai_bots,
        "utm_params_blocked": utm_blocked,
    }


def match_robots_pattern(pattern: str, path: str) -> int | None:
    """RFC 9309 §2.2.2 path matcher (* wildcards and trailing $ anchor).

    Returns match priority (UTF-8 octet length of pattern, matching google/robotstxt)
    or None if the rule does not match path. Empty patterns are ignored per RFC 9309.
    """
    if not pattern:
        return None
    end_anchored = pattern.endswith("$")
    body = pattern[:-1] if end_anchored else pattern
    regex_parts = [re.escape(part) for part in body.split("*")]
    regex = "^" + ".*".join(regex_parts) + ("$" if end_anchored else "")
    if re.match(regex, path):
        return len(pattern.encode("utf-8"))
    return None


def evaluate_bot_access(parsed: dict, bot_name: str, path: str = "/") -> str:
    """Evaluate RFC 9309 access for bot_name on any URL path.

    Per RFC 9309 §2.2.1-2.2.2:
      - Named User-agent group overrides '*' completely (no rule merging with '*').
      - Longest matching pattern wins; Allow wins ties of equal length.
      - Empty Disallow allows all paths.
    Returns 'disallow', 'allow_public' (named group), or 'allow_wildcard' ('*' fallback).
    """
    groups = parsed["groups"]
    key = bot_name.lower()
    is_named = key in groups
    rules = groups.get(key) if is_named else groups.get("*", [])

    best_len = -1
    best_directive = "allow"
    for directive, pattern in rules:
        match_len = match_robots_pattern(pattern, path)
        if match_len is None:
            continue
        if match_len > best_len or (match_len == best_len and directive == "allow"):
            best_len = match_len
            best_directive = directive

    if best_directive == "disallow":
        return "disallow"
    return "allow_public" if is_named else "allow_wildcard"


def evaluate_bot_root_access(parsed: dict, bot_name: str) -> str:
    """Return 'disallow', 'allow_public' (named group), or 'allow_wildcard' (* fallback) for '/'."""
    return evaluate_bot_access(parsed, bot_name, path="/")


def fetch_url(url: str, timeout: int = 12) -> tuple[int, str, int]:
    """Return (http_status, body_text, byte_length). Never raises on HTTP errors."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, raw.decode("utf-8", errors="replace"), len(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read() if exc.fp else b""
        return exc.code, raw.decode("utf-8", errors="replace"), len(raw)
    except Exception:
        return 0, "", 0


def audit_domain(brand: str, domain: str, verified_date: str | None = None) -> tuple[dict, dict]:
    """Audit one domain live and return (csv_row, raw_evidence)."""
    today = verified_date or date.today().isoformat()
    robots_status, robots_body, robots_bytes = fetch_url(f"https://{domain}/robots.txt")
    llms_status, _, llms_bytes = fetch_url(f"https://{domain}/llms.txt")

    parsed = parse_robots_txt(robots_body if robots_status == 200 else "")
    named = parsed["named_ai_bots"]
    if len(named) >= 3:
        explicit_label = f"yes ({len(named)} bots)"
    elif named:
        explicit_label = f"partial ({', '.join(named)})"
    else:
        explicit_label = "no"

    row = {
        "brand": brand,
        "domain": domain,
        "verified_date": today,
        "robots_status": robots_status,
        "robots_rule_count": parsed["rule_count"],
        "explicit_ai_agent_rules": explicit_label,
        "oai_searchbot": evaluate_bot_root_access(parsed, "OAI-SearchBot"),
        "perplexitybot": evaluate_bot_root_access(parsed, "PerplexityBot"),
        "claude_searchbot": evaluate_bot_root_access(parsed, "Claude-SearchBot"),
        "gptbot": evaluate_bot_root_access(parsed, "GPTBot"),
        "amazonbot": evaluate_bot_root_access(parsed, "Amazonbot"),
        "utm_params_blocked": "yes" if parsed["utm_params_blocked"] else "no",
        "llms_txt_status": llms_status,
        "llms_txt_bytes": llms_bytes if llms_status == 200 else 0,
        "sitemap_count": len(parsed["sitemaps"]),
    }
    raw = {
        "brand": brand,
        "domain": domain,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "robots_status": robots_status,
        "robots_bytes": robots_bytes,
        "llms_txt_status": llms_status,
        "llms_txt_bytes": llms_bytes if llms_status == 200 else 0,
        "named_ai_bots": named,
        "community_ai_bots": parsed["community_ai_bots"],
        "sitemaps": parsed["sitemaps"],
        "verdict": row,
    }
    return row, raw


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--domains",
        default="",
        help="Comma-separated domains (default: 5 SaaS benchmark brands)",
    )
    parser.add_argument("--csv", type=Path, help="Optional CSV output path")
    parser.add_argument("--json", type=Path, help="Optional raw evidence JSON output path")
    args = parser.parse_args(argv)

    targets = (
        [(d.strip().split(".")[0].title(), d.strip().lower()) for d in args.domains.split(",") if d.strip()]
        if args.domains
        else DEFAULT_BRANDS
    )
    rows: list[dict] = []
    evidence: list[dict] = []
    for brand, domain in targets:
        row, raw = audit_domain(brand, domain)
        rows.append(row)
        evidence.append(raw)
        print(
            f"  {brand:<10} {domain:<14} robots={row['robots_status']} "
            f"rules={row['robots_rule_count']:<3} ai_rules={row['explicit_ai_agent_rules']:<20} "
            f"llms={row['llms_txt_status']} ({row['llms_txt_bytes']}B)"
        )

    if args.csv and rows:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nWrote CSV -> {args.csv}")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote raw evidence JSON -> {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
