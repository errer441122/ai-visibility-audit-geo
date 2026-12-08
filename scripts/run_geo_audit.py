"""Reproducible Multi-Run & Paraphrase-Variant GEO Visibility Audit Runner.

Implements the exact measurement rules in methodology/geo-measurement-framework.md:
  1. Locked query set with explicit branded vs. non-branded separation.
  2. Multi-run sampling (--runs N) and paraphrase variants to compute stability bands.
  3. Provider errors excluded cleanly from answered denominators and flagged transparently.
  4. Exact integer-auditable Share of Voice, average rank, cited third-party domains,
     and strict gap taxonomy ("all_engine_gap" vs "engine_specific_gap").
  5. Upfront upper-bound API cost estimate (--dry-run by default: zero network calls).

Pure Python standard library.

Usage:
    python scripts/run_geo_audit.py                              # dry-run + cost ceiling
    python scripts/run_geo_audit.py --live --runs 2 --out data/geo-audit-raw.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

UNIT_COST_EUR = {
    "gemini": 0.04,
    "openai": 0.012,
    "perplexity": 0.014,
    "claude": 0.04,
}


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = (p.strip() for p in line.split("=", 1))
        if key and key not in os.environ:
            os.environ[key] = val.strip("'\"")


def extract_brand_order(text: str, brands: list[str]) -> list[str]:
    """Return distinct brands mentioned in text, ordered by first appearance."""
    found: list[tuple[int, str]] = []
    for brand in brands:
        m = re.search(rf"\b{re.escape(brand)}\b", text, re.I)
        if m:
            found.append((m.start(), brand))
    found.sort(key=lambda item: item[0])
    return [brand for _, brand in found]


def extract_domains(urls: list[str]) -> list[str]:
    """Normalize cited URLs to bare hostnames (strip www.)."""
    domains: list[str] = []
    for u in urls:
        host = urlparse(u).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        if host:
            domains.append(host)
    return sorted(set(domains))


def score_audit(config: dict, records: list[dict]) -> dict:
    """Compute exact, mathematically verifiable GEO metrics from raw run records.

    Each record requires:
      query_id, variant, branded (bool), engine, run_index,
      status ("ok" | "error"), answer_text (str), cited_urls (list[str])
    """
    target = config["target_brand"]
    all_brands = [target, *config["competitors"]]

    non_branded_records = [r for r in records if not r.get("branded")]
    answered_nb = [r for r in non_branded_records if r.get("status") == "ok"]
    error_records = [r for r in records if r.get("status") != "ok"]

    # Mentions & positions strictly on answered NON-BRANDED runs
    nb_mentions: Counter[str] = Counter()
    nb_positions: dict[str, list[int]] = defaultdict(list)
    engine_totals: Counter[str] = Counter()
    engine_target_hits: Counter[str] = Counter()
    cited_domains: Counter[str] = Counter()
    by_intent_hits: dict[str, list[bool]] = defaultdict(list)
    by_variant_hits: dict[tuple[str, str], list[bool]] = defaultdict(list)
    by_query_engine: dict[str, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))

    for rec in answered_nb:
        engine = rec["engine"]
        engine_totals[engine] += 1
        ordered = extract_brand_order(rec.get("answer_text", ""), all_brands)
        target_present = target in ordered
        if target_present:
            engine_target_hits[engine] += 1
        for rank, brand in enumerate(ordered, start=1):
            nb_mentions[brand] += 1
            nb_positions[brand].append(rank)
        for dom in extract_domains(rec.get("cited_urls", [])):
            cited_domains[dom] += 1
        qid = rec["query_id"]
        by_intent_hits[qid].append(target_present)
        by_variant_hits[(qid, rec["variant"])].append(target_present)
        by_query_engine[qid][engine].append(target_present)

    total_nb_mentions = sum(nb_mentions.values())
    share_of_voice = []
    for brand in all_brands:
        count = nb_mentions[brand]
        pct = round((100.0 * count) / total_nb_mentions, 1) if total_nb_mentions else 0.0
        avg_pos = round(sum(nb_positions[brand]) / len(nb_positions[brand]), 2) if nb_positions[brand] else None
        share_of_voice.append({
            "brand": brand,
            "non_branded_mentions": count,
            "share_of_voice_pct": pct,
            "avg_position": avg_pos,
        })
    share_of_voice.sort(key=lambda x: (-x["non_branded_mentions"], x["avg_position"] or 99))

    engine_breakdown = {}
    for engine in sorted({r["engine"] for r in records}):
        nb_ans = engine_totals[engine]
        nb_hits = engine_target_hits[engine]
        nb_err = sum(1 for r in non_branded_records if r["engine"] == engine and r["status"] != "ok")
        br_err = sum(1 for r in records if r.get("branded") and r["engine"] == engine and r["status"] != "ok")
        engine_breakdown[engine] = {
            "non_branded_answered": nb_ans,
            "non_branded_target_hits": nb_hits,
            "non_branded_visibility_pct": round((100.0 * nb_hits) / nb_ans, 1) if nb_ans else None,
            "non_branded_errors": nb_err,
            "branded_errors": br_err,
        }

    # Strict gap taxonomy: never claim "completely absent" when an engine cited the brand
    all_engine_gaps = []
    engine_specific_gaps = []
    wording_sensitive = []
    for qid, hits in sorted(by_intent_hits.items()):
        hit_count = sum(hits)
        if hit_count == 0:
            all_engine_gaps.append({"query_id": qid, "hits": 0, "answered_runs": len(hits)})
        elif hit_count < len(hits):
            missing_engines = [eng for eng, eh in sorted(by_query_engine[qid].items()) if not any(eh)]
            engine_specific_gaps.append({
                "query_id": qid,
                "hits": hit_count,
                "answered_runs": len(hits),
                "missing_engines": missing_engines,
            })
        variant_rates = [
            sum(vh) / len(vh) for (q, _v), vh in by_variant_hits.items() if q == qid and vh
        ]
        if len(variant_rates) >= 2 and (max(variant_rates) - min(variant_rates)) >= 0.5:
            wording_sensitive.append({
                "query_id": qid,
                "min_variant_rate": round(min(variant_rates), 2),
                "max_variant_rate": round(max(variant_rates), 2),
            })

    pooled_hits = sum(engine_target_hits.values())
    pooled_ans = len(answered_nb)
    return {
        "target_brand": target,
        "total_calls": len(records),
        "total_errors": len(error_records),
        "non_branded_answered": pooled_ans,
        "non_branded_pooled_visibility_pct": round((100.0 * pooled_hits) / pooled_ans, 1) if pooled_ans else None,
        "non_branded_total_mentions": total_nb_mentions,
        "share_of_voice": share_of_voice,
        "engine_breakdown": engine_breakdown,
        "top_cited_domains": dict(cited_domains.most_common(15)),
        "all_engine_gaps": all_engine_gaps,
        "engine_specific_gaps": engine_specific_gaps,
        "wording_sensitive_intents": wording_sensitive,
    }


def _http_post(url: str, headers: dict, body: dict, timeout: int = 45) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


SECRET_RE = re.compile(r"(?<![A-Za-z0-9_-])(AIza[0-9A-Za-z_-]{20,}|sk-ant-[0-9A-Za-z_-]{15,}|sk-[0-9A-Za-z_-]{15,}|pat-[a-z0-9-]{15,})|key=[^&\s\"']+")


def redact_secrets(text: str) -> str:
    return SECRET_RE.sub("[REDACTED]", text)


def parse_openai_response(data: dict) -> tuple[str, list[str], int]:
    """Answer text, cited URLs and the number of web searches the model actually ran."""
    text = data.get("output_text", "")
    urls: list[str] = []
    searches = 0
    for item in data.get("output", []):
        if item.get("type") == "web_search_call" and (item.get("action") or {}).get("type", "search") == "search":
            searches += 1
        for content in item.get("content") or []:
            if content.get("type") == "output_text":
                if not data.get("output_text"):
                    text += content.get("text", "")
                for ann in content.get("annotations", []):
                    if ann.get("url") and ann["url"] not in urls:
                        urls.append(ann["url"])
    return text, urls, searches


def query_engine(engine: str, prompt: str) -> tuple[str, list[str], int | None]:
    """Query one live web-search-enabled AI engine: (answer_text, cited_urls, web_searches or None if not reported)."""
    if engine == "gemini":
        key = os.environ["GEMINI_API_KEY"]
        data = _http_post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
            {"x-goog-api-key": key},
            {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]},
        )
        cand = (data.get("candidates") or [{}])[0]
        parts = cand.get("content", {}).get("parts", [])
        text = "\n".join(p.get("text", "") for p in parts)
        chunks = cand.get("groundingMetadata", {}).get("groundingChunks", [])
        urls = [c.get("web", {}).get("uri", "") for c in chunks if c.get("web", {}).get("uri")]
        return text, urls, None

    if engine == "openai":
        key = os.environ["OPENAI_API_KEY"]
        # tool_choice "required": the model must search the web before answering, or it would answer from memory
        data = _http_post(
            "https://api.openai.com/v1/responses",
            {"Authorization": f"Bearer {key}"},
            {"model": "gpt-4o-mini", "tools": [{"type": "web_search"}], "tool_choice": "required", "input": prompt},
            timeout=90,
        )
        return parse_openai_response(data)

    if engine == "perplexity":
        key = os.environ["PERPLEXITY_API_KEY"]
        data = _http_post(
            "https://api.perplexity.ai/chat/completions",
            {"Authorization": f"Bearer {key}"},
            {"model": "sonar", "messages": [{"role": "user", "content": prompt}]},
        )
        text = data["choices"][0]["message"]["content"]
        return text, list(data.get("citations", [])), None

    if engine == "claude":
        key = os.environ["ANTHROPIC_API_KEY"]
        data = _http_post(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
            {
                "model": "claude-haiku-4-5",
                "max_tokens": 1024,
                "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}],
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        text_parts = []
        urls = []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text_parts.append(block.get("text", ""))
                for cite in block.get("citations") or []:
                    if cite.get("url"):
                        urls.append(cite["url"])
        return "\n".join(text_parts), urls, None

    raise ValueError(f"Unknown engine: {engine}")


def available_engines() -> list[str]:
    mapping = [
        ("gemini", "GEMINI_API_KEY"),
        ("openai", "OPENAI_API_KEY"),
        ("perplexity", "PERPLEXITY_API_KEY"),
        ("claude", "ANTHROPIC_API_KEY"),
    ]
    return [eng for eng, env_var in mapping if os.environ.get(env_var)]


def estimate_cost(config: dict, engines: list[str], runs: int) -> dict:
    variant_count = sum(len(q["variants"]) for q in config["queries"])
    calls_per_engine = variant_count * runs
    by_engine = {e: round(calls_per_engine * UNIT_COST_EUR[e], 3) for e in engines}
    return {
        "engines": engines,
        "query_variants": variant_count,
        "runs_per_variant": runs,
        "total_calls": calls_per_engine * len(engines),
        "upper_bound_eur_by_engine": by_engine,
        "upper_bound_total_eur": round(sum(by_engine.values()), 3),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("data/query-set-productivity-it.json"),
        help="Locked query set JSON",
    )
    parser.add_argument("--runs", type=int, default=2, help="Repetitions per query variant (default: 2)")
    parser.add_argument("--engines", default="", help="Optional comma-separated subset of engines (e.g. openai,gemini)")
    parser.add_argument("--live", action="store_true", help="Call live AI search APIs (default: dry-run)")
    parser.add_argument("--out", type=Path, default=Path("data/geo-audit-raw.json"), help="Raw JSON output path")
    args = parser.parse_args(argv)

    load_dotenv(Path(".env"))
    config = json.loads(args.config.read_text(encoding="utf-8"))
    requested = [e.strip().lower() for e in args.engines.split(",") if e.strip()]
    if requested:
        unknown = [e for e in requested if e not in UNIT_COST_EUR]
        if unknown:
            raise SystemExit(f"Unknown engine(s): {', '.join(unknown)}")
        engines = requested
    else:
        engines = available_engines() if args.live else list(UNIT_COST_EUR.keys())
    plan = estimate_cost(config, engines, args.runs)

    if not args.live:
        print("DRY RUN (zero network calls) — Upper-bound audit plan:")
        print(json.dumps(plan, indent=2))
        print("\nSet provider keys in .env and pass --live to execute and record raw responses.")
        return 0

    if not engines:
        raise SystemExit("No API keys configured (GEMINI_API_KEY / OPENAI_API_KEY / PERPLEXITY_API_KEY / ANTHROPIC_API_KEY).")

    records: list[dict] = []
    for engine in engines:
        for q in config["queries"]:
            for variant in q["variants"]:
                for run_idx in range(1, args.runs + 1):
                    try:
                        text, urls, searches = query_engine(engine, variant)
                        records.append({
                            "query_id": q["id"],
                            "intent": q["intent"],
                            "variant": variant,
                            "branded": bool(q.get("branded", False)),
                            "engine": engine,
                            "run_index": run_idx,
                            "status": "ok",
                            "answer_text": text,
                            "cited_urls": urls,
                            "web_searches": searches,
                        })
                        print(f"  [ok] {engine:<10} {q['id']} run {run_idx}/{args.runs}")
                    except Exception as exc:
                        safe_err = redact_secrets(str(exc))[:250]
                        records.append({
                            "query_id": q["id"],
                            "intent": q["intent"],
                            "variant": variant,
                            "branded": bool(q.get("branded", False)),
                            "engine": engine,
                            "run_index": run_idx,
                            "status": "error",
                            "error": safe_err,
                            "answer_text": "",
                            "cited_urls": [],
                        })
                        print(f"  [error] {engine:<10} {q['id']} run {run_idx}/{args.runs}: {safe_err}")

    summary = score_audit(config, records)
    ok = [r for r in records if r["status"] == "ok"]
    summary["answers_with_web_search"] = sum(1 for r in ok if r.get("web_searches"))
    summary["answers_with_cited_sources"] = sum(1 for r in ok if r.get("cited_urls"))
    summary["web_searches_total"] = sum(r.get("web_searches") or 0 for r in ok)
    bundle = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "cost_plan": plan,
        "summary": summary,
        "records": records,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSaved auditable raw responses + summary -> {args.out}")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
