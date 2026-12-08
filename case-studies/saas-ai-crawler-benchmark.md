# Live 5-Brand SaaS AI Crawler Benchmark (`robots.txt` & `/llms.txt`)

**Verification date:** `2026-12-08` (live HTTPS checks run via [`scripts/audit_ai_crawlers.py`](../scripts/audit_ai_crawlers.py))  
**Brands benchmarked:** `asana.com`, `notion.so`, `clickup.com`, `airtable.com`, `coda.io`  
**Raw outputs:** [`saas-ai-crawler-benchmark.csv`](saas-ai-crawler-benchmark.csv) · [`data/crawler-audit-raw.json`](../data/crawler-audit-raw.json)

Reproduce this benchmark at any time:

```bash
python scripts/audit_ai_crawlers.py --csv case-studies/saas-ai-crawler-benchmark.csv --json data/crawler-audit-raw.json
```

---

## Why This Check Matters Before Optimizing Content

Before investing in GEO content or Digital PR, a Marketing Operations / AEO team must verify the **upstream layer**: *can AI search and retrieval crawlers actually read the site without being blocked or trapped in parameterized URLs?*

Crucially, **training bots** (`GPTBot`, `ClaudeBot`, `Google-Extended`) are separate from **live AI search & user-fetch bots** (`OAI-SearchBot`, `ChatGPT-User`, `Claude-SearchBot`, `PerplexityBot`). Under RFC 9309, a bot that matches an explicit `User-agent:` group ignores `User-agent: *` — so path exclusions must be repeated inside each explicit group.

---

## Live Benchmark Results (`2026-12-08`)

| Brand | Allow/Disallow Directives | Explicit AI Agent Rules | Search Bots (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`) | `GPTBot` | `Amazonbot` | UTM Params Blocked | `/llms.txt` | Sitemaps |
| --- | ---: | --- | --- | --- | --- | --- | --- | ---: |
| **Asana** (`asana.com`) | 32 | **Yes (15 bots)** | `allow_public` | `allow_public` | `allow_public` | No | **200 OK** (24.7 KB) | 1 |
| **Notion** (`notion.so`) | 17 | Partial (`Amazonbot`) | `allow_wildcard` | `allow_wildcard` | **Disallow** | No | **200 OK** (6.8 KB) | 11 |
| **ClickUp** (`clickup.com`) | 37 | No (`*`) | `allow_wildcard` | `allow_wildcard` | `allow_wildcard` | **Yes** | **200 OK** (8.8 KB) | 2 |
| **Airtable** (`airtable.com`) | 19 | No (`*`) | `allow_wildcard` | `allow_wildcard` | `allow_wildcard` | **Yes** | 404 | 1 |
| **Coda** (`coda.io`) | 4 | No (`*`) | `allow_wildcard` | `allow_wildcard` | `allow_wildcard` | No | 404 | 1 |

---

## Actionable Takeaways for Any Marketing / AEO Team

1. **Adopt explicit AI-agent groups (like Asana)** when Legal or Security wants separate governance for training vs. live retrieval bots — while repeating gated path exclusions (`/thank-you/`, `/download/`) inside each named group per RFC 9309.
2. **Block parameterized campaign URLs (like ClickUp and Airtable)** (`Disallow: /*utm_*`, `/*gclid=`, `/*fbclid=`) to keep paid-media URLs from diluting crawl budget and splitting canonical citations.
3. **Treat `/llms.txt` pragmatically:** 3 of the 5 leaders publish one (`Asana`, `Notion`, `ClickUp`), while independent crawl studies show minimal autonomous pickup — prioritize clean sitemaps (like Notion's 11 segmented sitemaps), structured pricing/FAQ HTML, and third-party Source Gap coverage first.
