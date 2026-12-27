"""Conta chi viene nominato nelle risposte salvate. Non usa Internet e non serve nessuna chiave.

    python caso-notion/conta.py               # le 16 risposte dell'8 dicembre 2026
    python caso-notion/conta.py nuove.json    # quelle raccolte con chiedi.py

È lo script del caso Notion, estratto dal programma completo. Usa solo la libreria standard di Python.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

QUI = Path(__file__).parent
SCHEDA_FONTE = re.compile(r"^[ \t]*\[[^\]\n]*\]\(https?://[^)\s]*\)[ \t]*$", re.M)
INDIRIZZO = re.compile(r"\(https?://[^)\s]*\)")


def nominati(risposta: str, marchi: list[str]) -> list[str]:
    """I marchi nominati, nell'ordine in cui compaiono.

    Il titolo di una pagina citata non è un consiglio: "[10 Notion alternatives](https://...)" non nomina Notion.
    """
    testo = INDIRIZZO.sub("", SCHEDA_FONTE.sub("", risposta))
    dove = {m: t.start() for m in marchi if (t := re.search(rf"\b{re.escape(m)}\b", testo, re.I))}
    return sorted(dove, key=dove.get)


def conta(risposte: list[dict], marchio: str, concorrenti: list[str]) -> dict:
    """Solo risposte arrivate, e solo a domande che non contengono già il nome del marchio."""
    per_domanda, volte, primo = {}, Counter(), Counter()
    for r in risposte:
        if r["status"] != "ok" or r["branded"]:
            continue
        nomi = nominati(r["answer_text"], [marchio, *concorrenti])
        per_domanda.setdefault(r["query_id"], []).append(nomi)
        volte.update(nomi)
        primo.update(nomi[:1])
    perse = [d for d, liste in per_domanda.items() if not any(marchio in nomi for nomi in liste)]
    return {"per_domanda": per_domanda, "volte": volte, "primo": primo, "perse": perse}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    d = json.loads((QUI / "domande.json").read_text(encoding="utf-8"))
    salvate = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else QUI / "risposte.json").read_text(encoding="utf-8"))
    marchio = d["target_brand"]
    c = conta(salvate["records"], marchio, d["competitors"])
    testi = {q["id"]: " / ".join(q["variants"]) for q in d["queries"]}
    for qid, liste in c["per_domanda"].items():
        altri = Counter(n for nomi in liste for n in nomi if n != marchio)
        print(f"{qid}  {testi[qid]}")
        print(f"     {marchio}: {sum(marchio in nomi for nomi in liste)} su {len(liste)}"
              f"   altri: {', '.join(f'{n} {k}' for n, k in altri.most_common()) or 'nessuno in elenco'}")
    totale = sum(map(len, c["per_domanda"].values()))
    print(f"\nDomande in cui {marchio} non compare mai: {len(c['perse'])} su {len(c['per_domanda'])} ({', '.join(c['perse'])})")
    print(f"\n{'Marchio':<12} nominato in {totale} risposte / per primo")
    for nome, k in c["volte"].most_common():
        print(f"{nome:<12} {k:>3} / {c['primo'][nome]}")


if __name__ == "__main__":
    main()
