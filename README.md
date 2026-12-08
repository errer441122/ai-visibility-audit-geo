# AI Visibility Audit — GEO Toolkit, Methodology & Live AI-Crawler Benchmark

🇮🇹 **In italiano:** toolkit Python riproducibile per Generative Engine Optimization (GEO / AEO): audit live `robots.txt` e `/llms.txt`, parser dei log server per 18 crawler AI e runner multi-run con JSON grezzi verificabili per Gemini, GPT, Perplexity e Claude. [Apri la pagina in italiano](https://errer441122.github.io/ai-visibility-audit-geo/?lang=it)

> **What is real and runnable here:** this repository contains **open, zero-dependency Python tooling** (`scripts/`), CI-verified unit tests (`tests/`), a **live-fetched 5-brand SaaS `robots.txt` & `/llms.txt` benchmark** (`case-studies/saas-ai-crawler-benchmark.csv` + raw timestamped JSON in `data/crawler-audit-raw.json`), an interactive RFC 9309 `robots.txt` builder on GitHub Pages, the GEO measurement framework, and an **archived multi-run audit** (OpenAI with web search required, 16 answers, `data/geo-audit-raw.json`).
>
> **Scope note on the earlier local prototype:** an earlier June 2026 local-only prototype UI (`assets/ui-landing.png`, `assets/ui-report-top.png`) ran a small 5-query single-run Notion check without archiving raw responses. Those single-run figures have been **retired** after a self-audit caught small-sample and aggregation inconsistencies (see [`case-studies/notion-live-audit-summary.md`](case-studies/notion-live-audit-summary.md)) and replaced by the open, auditable multi-run runner in [`scripts/run_geo_audit.py`](scripts/run_geo_audit.py).

**[Explore the interactive showcase & `robots.txt` builder](https://errer441122.github.io/ai-visibility-audit-geo/)**

---

## Reproducible Python Toolkit (`scripts/`, pure standard library)

Every core layer of the GEO methodology is runnable from the command line with zero third-party packages:

| Tool | Command | What it does |
| --- | --- | --- |
| **1. Live AI-Crawler Governance Audit** | `python scripts/audit_ai_crawlers.py --csv case-studies/saas-ai-crawler-benchmark.csv --json data/crawler-audit-raw.json` | Fetches live HTTPS `robots.txt` and `/llms.txt`, runs a full RFC 9309 §2.2.2 path matcher (`*` wildcards, `$` end-of-URL anchor, longest-match + `Allow` tie-break verified against `google/robotstxt` edge cases), tracks 18 primary vendor AI bots plus extended [`ai.robots.txt`](https://github.com/ai-robots-txt/ai.robots.txt) community bots, detects UTM crawl-budget blocks and sitemap counts, and saves raw timestamped evidence. |
| **2. Server Log AI-Crawler Parser** | `python scripts/parse_ai_crawler_logs.py data/sample-access.log` | Parses Nginx/Apache Combined Log Format and Cloudflare Logpush NDJSON to classify **18 vendor-documented AI crawlers** (`ai_search`, `live_user_fetch`, `model_training`), status classes, top paths, and `403`/`404` blocks invisible to GA4. |
| **3. Multi-Run & Paraphrase GEO Runner** | `python scripts/run_geo_audit.py` *(dry-run)* · `python scripts/run_geo_audit.py --live --runs 2` | Computes upfront API cost ceiling before execution; in `--live` mode queries Gemini, OpenAI GPT, Perplexity and/or Claude across locked non-branded query variants, archives raw responses, and enforces strict mathematical invariants (branded errors never alter non-branded denominators; Share of Voice sums from integer mentions; all-engine gaps separated from engine-specific gaps). |

Run the full test suite locally (also executed in GitHub Actions CI):

```bash
python -m unittest discover -s tests -v
python scripts/parse_ai_crawler_logs.py data/sample-access.log
python scripts/run_geo_audit.py
```

---

## The Business Problem

Buyers increasingly ask **ChatGPT, Google Gemini, Perplexity, and Claude** for category recommendations before clicking a traditional Google result. Most teams face three blind spots:

1. **Single-prompt vanity scores:** Asking an LLM once produces a noisy sample. Research on LLM annotation variance (Camuffo, Gambardella et al., *Variance-Aware LLM Annotation for Strategy Research*, arXiv 2601.02370) shows small prompt/model choices shift outputs by **12–85 percentage points**; while that paper studies text annotation rather than brand visibility, the same underlying variance makes single-run visibility scores unreliable.
2. **Missing the Source Layer:** B2B buyers validate AI answers on third-party sources (*Forrester, The State of Business Buying 2026*). Tracking **which external domains AI engines cite** turns GEO into concrete Digital PR, directory, and comparison-page priorities.
3. **GA4 is blind to AI crawlers:** AI retrieval and training bots (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `GPTBot`) do not execute JavaScript, so GA4 records zero visits from them — only `robots.txt` audits and server logs show what AI engines can actually read.

---

## Live-Verified 5-Brand SaaS AI Crawler Benchmark (`2026-12-08`)

Generated live by [`scripts/audit_ai_crawlers.py`](scripts/audit_ai_crawlers.py) · Raw data: [`case-studies/saas-ai-crawler-benchmark.csv`](case-studies/saas-ai-crawler-benchmark.csv) · Timestamped JSON: [`data/crawler-audit-raw.json`](data/crawler-audit-raw.json) · Write-up: [`case-studies/saas-ai-crawler-benchmark.md`](case-studies/saas-ai-crawler-benchmark.md)

| Brand | `robots.txt` Directives | Explicit AI Agent Rules | Search Bots (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`) | `GPTBot` | `Amazonbot` | UTM Params Blocked | `/llms.txt` | Sitemaps |
| --- | ---: | --- | --- | --- | --- | --- | --- | ---: |
| **Asana** (`asana.com`) | 32 | **Yes (15 bots)** | `allow_public` | `allow_public` | `allow_public` | No | **200 OK** (24.7 KB) | 1 |
| **Notion** (`notion.so`) | 17 | Partial (`Amazonbot`) | `allow_wildcard` | `allow_wildcard` | **Disallow** | No | **200 OK** (6.8 KB) | 11 |
| **ClickUp** (`clickup.com`) | 37 | No (`*`) | `allow_wildcard` | `allow_wildcard` | `allow_wildcard` | **Yes** | **200 OK** (8.8 KB) | 2 |
| **Airtable** (`airtable.com`) | 19 | No (`*`) | `allow_wildcard` | `allow_wildcard` | `allow_wildcard` | **Yes** | 404 | 1 |
| **Coda** (`coda.io`) | 4 | No (`*`) | `allow_wildcard` | `allow_wildcard` | `allow_wildcard` | No | 404 | 1 |

---

## Archived Multi-Run Audit (`2026-12-08`, OpenAI, web search required)

`python scripts/run_geo_audit.py --live --engines openai --runs 2` on the locked Italian productivity query set ([`data/query-set-productivity-it.json`](data/query-set-productivity-it.json)): 8 variants × 2 runs = 16 answers from `gpt-4o-mini`. The model **must search the web before answering** (`tool_choice: "required"`): all 16 answers ran one search and cited sources, 107 citations from 62 domains, 0 errors. Every answer, citation and search count is in [`data/geo-audit-raw.json`](data/geo-audit-raw.json).

| Brand | Named in the 14 non-branded answers | Share of voice | Average position |
| --- | ---: | ---: | ---: |
| **Notion** | 7 | 63.6% | 1.0 |
| ClickUp | 4 | 36.4% | 1.0 |
| Airtable | 0 | 0% | – |
| Coda | 0 | 0% | – |

- **Where Notion is missing.** Never named for "miglior software per gestione progetti e automazione task team" or "software all in one per documenti e project management" (0 of 2 each), and once in 4 answers about centralising team information. It is named in all 4 wiki answers and both pricing answers.
- **The competitor set misses the most-named tool.** Confluence appears in 8 of the 14 non-branded answers, more than Notion; Asana and SharePoint in 4. Only Notion, ClickUp, Airtable and Coda are scored.
- **Searching changes the result.** The first run on the same day let the model answer from memory: only 4 of 16 answers searched, and Notion was named in 14 of 14. That run is kept in [`data/geo-audit-2026-12-08-search-not-forced.json`](data/geo-audit-2026-12-08-search-not-forced.json).
- **Limits.** One engine and 16 answers; `gpt-4o-mini` through the API is not what a person sees in ChatGPT. Gemini, Perplexity and Claude were not run.
- **Cost.** 16 searches at the list price of $10 per 1,000, plus tokens: about $0.19.

---

## What I Deliberately Left Out (Anti-Roadmap)

1. **No fake "Prompt Volume" estimates:** AI platforms do not publish prompt search volumes.
2. **No `llms.txt` hype score:** Independent crawl studies (Ahrefs, June 2026) found ~97% of `llms.txt` files receive zero bot discovery requests; logged strictly as an informational signal.
3. **No autonomous AI CMS publishing:** Publishing unreviewed AI articles damages B2B authority; outputs are structured briefs reviewed by humans.
4. **Honest measurement boundaries:** API responses with live web search reflect real retrieval sources, but differ from personalized consumer chat sessions; GA4 AI referral traffic is always reported as a **minimum floor**.

---

## Repository Structure

| Path | Content |
| --- | --- |
| `scripts/audit_ai_crawlers.py` | Live HTTPS RFC 9309 `robots.txt` & `/llms.txt` auditor (pure stdlib) |
| `scripts/parse_ai_crawler_logs.py` | Nginx/Apache Combined & Cloudflare NDJSON log parser for 18 AI crawlers |
| `scripts/run_geo_audit.py` | Multi-run + paraphrase GEO audit runner & mathematically verified scorer |
| `tests/test_geo_tools.py` | Unit tests covering RFC 9309 parsing, log classification, and SoV/gap math invariants |
| `data/query-set-productivity-it.json` | Locked Italian productivity query set with paraphrase variants (ready for `--live`) |
| `data/geo-audit-raw.json` | Answers, cited URLs, search counts and summary of the `2026-12-08` OpenAI run with web search required (16 answers) |
| `data/geo-audit-2026-12-08-search-not-forced.json` | The first run of the same day, when the model could answer from memory (kept for comparison) |
| `data/crawler-audit-raw.json` | Raw timestamped evidence from the `2026-12-08` live 5-brand crawl check (includes `ai.robots.txt` community bot detection) |
| `data/sample-access.log` | Synthetic Nginx access log sample for testing `parse_ai_crawler_logs.py` |
| `methodology/geo-measurement-framework.md` | Complete GEO measurement protocol, 18-bot taxonomy & anti-roadmap |
| `methodology/api-unit-economics.md` | Upfront public API cost model per audit (`engines × variants × runs`) |
| `case-studies/saas-ai-crawler-benchmark.md` | Live-verified 5-brand SaaS crawler governance analysis |
| `case-studies/notion-live-audit-summary.md` | Audit post-mortem explaining why the earlier n=5 prototype readout was retired |
| `docs/index.html` | Interactive RFC 9309 `robots.txt` builder & benchmark showcase (GitHub Pages) |

## License

MIT. See [LICENSE](LICENSE).
