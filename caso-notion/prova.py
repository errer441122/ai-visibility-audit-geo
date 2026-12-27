"""python caso-notion/prova.py: i numeri scritti sulla pagina escono davvero dalle risposte salvate."""
import json
import os

from chiedi import chiedi, in_breve, leggi
from conta import QUI, conta, nominati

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
os.environ["OPENAI_API_KEY"] = "chiave\nspezzata"  # si ferma prima di collegarsi a Internet
try:
    chiedi("prova")
    raise SystemExit("doveva fermarsi")
except ValueError as e:
    assert "spezzata" in str(e) and in_breve(e) == "ValueError"
print("Tutto torna.")
