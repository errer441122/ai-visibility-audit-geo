"""python caso-notion/prova.py: i numeri scritti sulla pagina escono davvero dalle risposte salvate. Non si collega a nessuno."""
import json
import os

from chiedi import AI, cercato, chiedi, in_breve, leggi, riga_di
from conta import QUI, cambio, conta, nominati, trovate_e_citate

d = json.loads((QUI / "domande.json").read_text(encoding="utf-8"))
risposte = json.loads((QUI / "risposte.json").read_text(encoding="utf-8"))["records"]
c = conta(risposte, d["target_brand"], d["competitors"])

assert len(risposte) == 16 and all(r["web_searches"] == 1 and r["cited_urls"] for r in risposte)
assert c["perse"] == ["Q02", "Q03", "Q05"] and len(c["per_domanda"]) == 5
assert c["per_domanda"]["Q03"] == [["monday.com", "ClickUp", "Wrike", "Smartsheet", "Asana"]] * 2
assert (c["volte"]["Notion"], c["primo"]["Notion"], sum(map(len, c["per_domanda"].values()))) == (6, 2, 14)

assert nominati("[10 Notion alternatives](https://a.it/notion)\n**Slite** ([b.it](https://b.it/notion))", ["Notion", "Slite"]) == ["Slite"]
errore = {"status": "error", "branded": False, "query_id": "Q09", "answer_text": ""}
assert conta([errore], "Notion", [])["perse"] == []
assert leggi({"output": [{"type": "web_search_call", "action": {"type": "search"}}, {"type": "message", "content": [
    {"type": "output_text", "text": "ciao", "annotations": [{"url": "https://a.it"}]}]}]}) == ("ciao", ["https://a.it"], 1)
# Perplexity e Gemini: i link citati sono numeri che rimandano alle pagine trovate
perplexity = {"model": "perplexity/sonar", "output": [
    {"type": "search_results", "queries": ["a", "b"], "results": [{"id": 1, "url": "https://a.it"}, {"id": 2, "url": "https://b.it"}, {"id": 3, "url": "https://c.it"}]},
    {"type": "message", "content": [{"type": "output_text", "text": "**Slite**[2] e Notion[web:1][2], nel [2026] e [9]", "annotations": []}]}]}
assert leggi(perplexity) == ("**Slite**[2] e Notion[web:1][2], nel [2026] e [9]", ["https://b.it", "https://a.it"], 2)
assert nominati(leggi(perplexity)[0], ["Notion", "Slite"]) == ["Slite", "Notion"]
r = riga_di("perplexity", perplexity)
assert (r["status"], r["model_requested"], r["model"]) == ("ok", "perplexity/sonar", "perplexity/sonar")
# si salva anche che cosa ha cercato e che cosa ha trovato senza citarlo, con la data
perplexity["output"][0]["results"][2] |= {"title": "C", "last_updated": "2026-05-01", "date": "2024-01-01"}
r = riga_di("perplexity", perplexity)
assert r["search_queries"] == ["a", "b"] and r["found_pages"][2] == {"url": "https://c.it", "title": "C", "updated": "2026-05-01"} and r["asked_from"] is None
assert trovate_e_citate([r]) == "pagine trovate: 2 citate (0 con data), 1 scartate (1 con data, quella di mezzo 2026-05-01)"
assert trovate_e_citate(risposte) == ""  # a dicembre non si salvavano
assert cercato({"output": [{"type": "web_search_call", "action": {"type": "search", "queries": ["x", "y"]}}, {"type": "web_search_call", "action": {"type": "search", "query": "x"}},
                           {"type": "web_search_call", "action": {"type": "open_page", "url": "https://a.it"}}, {"type": "message", "content": []}]}) == (["x", "y"], [])
# la domanda Q02 ne contiene due: chiesta in un modo escono Confluence e Asana, nell'altro solo SharePoint
q02 = {v: {n for x in risposte if x["variant"] == v for n in nominati(x["answer_text"], [d["target_brand"], *d["competitors"]])} for v in d["queries"][1]["variants"]}
assert list(q02.values()) == [{"Confluence", "SharePoint", "Asana"}, {"SharePoint"}]

# ha risposto un modello diverso da quello chiesto: resta scritto. E una risposta a memoria non si conta
a_memoria = riga_di("gemini", {"model": "google/altro", "output": perplexity["output"][1:]})
assert (a_memoria["status"], a_memoria["error"], a_memoria["model_requested"], a_memoria["model"]) == ("error", "nessuna ricerca web", AI["gemini"][0], "google/altro")
assert riga_di("openai", {"output": []})["error"] == "risposta vuota"

# da una misura all'altra: con due risposte per domanda vale solo da mai a sempre
assert [cambio([False] * 2, [True] * 2), cambio([True] * 2, [False] * 2), cambio([False] * 2, [False, True]), cambio([True] * 2, [True] * 2), cambio([], [True])] == [
    "ORA SÌ", "ORA NO", "può essere un caso", "uguale", "manca una delle due misure"]
os.environ["OPENAI_API_KEY"] = "chiave\nspezzata"  # si ferma prima di collegarsi a Internet
try:
    chiedi("openai", "prova")
    raise SystemExit("doveva fermarsi")
except ValueError as e:
    assert "spezzata" in str(e) and in_breve(e) == "ValueError"
print("Tutto torna.")
