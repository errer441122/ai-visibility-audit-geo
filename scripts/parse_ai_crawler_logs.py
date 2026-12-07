"""Layer 1 AI Crawler Server Log Parser (Nginx/Apache Combined & Cloudflare NDJSON).

GA4 cannot observe AI crawlers because they do not execute JavaScript. This
script parses web-server access logs and classifies all 18 vendor-documented
AI crawler user-agents into three governance buckets:
  - ai_search        (feeds live retrieval indexes)
  - live_user_fetch  (real-time user-triggered fetches)
  - model_training   (base model training crawlers)

Pure Python standard library (zero external dependencies).

Usage:
    python scripts/parse_ai_crawler_logs.py data/sample-access.log
    python scripts/parse_ai_crawler_logs.py access.log --json reports/crawler-log-summary.json
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from audit_ai_crawlers import AI_BOTS

COMBINED_LOG_RE = re.compile(
    r'^\S+ \S+ \S+ \[[^\]]+\] "(?:[A-Z]+) (?P<path>\S+) [^"]+" (?P<status>\d{3}) \S+ "[^"]*" "(?P<ua>[^"]*)"'
)

BOT_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (category, bot, re.compile(re.escape(bot), re.I))
    for category, bots in AI_BOTS.items()
    for bot in bots
]


def classify_user_agent(ua: str) -> tuple[str, str] | None:
    """Return (category, canonical_bot_name) for a declared AI crawler UA, or None."""
    if not ua:
        return None
    for category, bot, pattern in BOT_PATTERNS:
        if pattern.search(ua):
            return category, bot
    return None


def iter_log_events(lines: list[str]):
    """Yield (path, status_code, user_agent) from Combined Log Format or Cloudflare JSON lines."""
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("{"):
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            path = str(obj.get("ClientRequestURI") or obj.get("path") or "/")
            status = int(obj.get("EdgeResponseStatus") or obj.get("status") or 0)
            ua = str(obj.get("ClientRequestUserAgent") or obj.get("user_agent") or "")
            yield path, status, ua
            continue
        match = COMBINED_LOG_RE.match(line)
        if match:
            yield match.group("path"), int(match.group("status")), match.group("ua")


def summarize_logs(lines: list[str]) -> dict:
    """Aggregate declared AI crawler hits by category, bot, status, and path."""
    total_lines = 0
    ai_hits = 0
    by_category: Counter[str] = Counter()
    by_bot: Counter[str] = Counter()
    by_status: Counter[str] = Counter()
    top_paths: Counter[str] = Counter()
    blocked_by_bot: dict[str, list[str]] = defaultdict(list)

    for path, status, ua in iter_log_events(lines):
        total_lines += 1
        found = classify_user_agent(ua)
        if not found:
            continue
        category, bot = found
        ai_hits += 1
        by_category[category] += 1
        by_bot[bot] += 1
        by_status[f"{status // 100}xx"] += 1
        clean_path = path.split("?", 1)[0]
        top_paths[clean_path] += 1
        if status in (401, 403, 404, 429):
            blocked_by_bot[bot].append(f"{status} {clean_path}")

    return {
        "total_requests_parsed": total_lines,
        "ai_crawler_requests": ai_hits,
        "ai_crawler_share": round(ai_hits / total_lines, 4) if total_lines else 0.0,
        "by_category": dict(by_category.most_common()),
        "by_bot": dict(by_bot.most_common()),
        "by_status_class": dict(sorted(by_status.items())),
        "top_paths": dict(top_paths.most_common(10)),
        "blocked_or_missing_hits": {k: sorted(v) for k, v in sorted(blocked_by_bot.items())},
        "disclosure": "Classification reflects the declared User-Agent string; spoofing verification requires reverse-DNS / vendor IP range checks.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log_file", type=Path, help="Nginx/Apache Combined Log or Cloudflare NDJSON file")
    parser.add_argument("--json", type=Path, help="Optional JSON summary output path")
    args = parser.parse_args(argv)

    lines = args.log_file.read_text(encoding="utf-8", errors="replace").splitlines()
    summary = summarize_logs(lines)
    print(json.dumps(summary, indent=2))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
