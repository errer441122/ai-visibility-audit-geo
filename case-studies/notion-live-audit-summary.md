# Notion Audit Note — Why the Earlier June 2026 Single-Run Readout Was Retired

An earlier version of this repository published a summary readout from a **June 2026 local-prototype run** (`assets/ui-landing.png`, `assets/ui-report-top.png`) that queried 5 Italian productivity prompts once across Gemini, OpenAI GPT, and Perplexity.

During a technical self-audit, three methodological and mathematical problems were identified in that early prototype output:

1. **Sample size contradicted our own methodology:** The framework requires multi-run sampling (2–3 repetitions), paraphrase variants, and 4 engines including Claude. The June prototype ran 5 queries × 1 run × 0 paraphrases across 3 engines without archiving raw JSON responses.
2. **Gap & error-denominator inconsistencies:** The prototype UI flagged 3 unbranded queries as "absent" even when at least one engine mentioned Notion (mixing *engine-specific gaps* with *all-engine absence*), and displayed Perplexity's provider error on the branded query (`recensioni Notion`) alongside a `33%` non-branded figure (`1/3`) that conflicted with having 4 non-branded answers.
3. **Unauditable Share of Voice weighting:** Without saved raw responses, the prototype's rounded Share of Voice percentages (`53% / 27% / 15% / 5%`) could not be reproduced from simple integer non-branded mention counts.

Rather than leave unverifiable or contradictory numbers published, those figures have been **retired**.

---

## Running a Fresh, Auditable Multi-Run Audit

The open runner [`scripts/run_geo_audit.py`](../scripts/run_geo_audit.py) enforces all three fixes automatically and is regression-tested in [`tests/test_geo_tools.py`](../tests/test_geo_tools.py):

- **Raw evidence saved by default:** Every prompt variant, run index, provider status, answer text, and cited URL is stored in `data/geo-audit-raw.json`.
- **Branded errors isolated from non-branded denominators:** Provider errors on branded queries are reported in `branded_errors` and never shrink `non_branded_answered`.
- **Strict gap taxonomy:** `all_engine_gaps` lists only intents with `0` hits across every answered run; partial coverage is separated into `engine_specific_gaps` and `wording_sensitive_intents`.
- **Exact integer Share of Voice:** Computed strictly from non-branded mention counts so every percentage can be checked by hand.

### Commands

```bash
# 1. Inspect the upfront upper-bound API cost ceiling (zero network calls)
python scripts/run_geo_audit.py --config data/query-set-productivity-it.json --runs 2

# 2. Configure one or more keys in .env (see .env.example) and execute live
python scripts/run_geo_audit.py --config data/query-set-productivity-it.json --runs 2 --live --out data/geo-audit-raw.json
```
