"""Conta chi viene nominato nelle risposte salvate. Non usa Internet e non serve nessuna chiave.

    python caso-notion/conta.py                          # le 16 risposte dell'8 dicembre 2026
    python caso-notion/conta.py nuove.json               # quelle raccolte con chiedi.py, un'AI alla volta
    python caso-notion/conta.py risposte.json nuove.json # che cosa è cambiato tra le due date, per la stessa AI

È lo script del caso Notion, estratto dal programma completo. Usa solo la libreria standard di Python.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import median_low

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


def trovate_e_citate(righe: list[dict]) -> str:
    """Le pagine citate accanto a quelle trovate e scartate, con la data di mezzo. Senza data vuol dire che non si sa, non che è vecchia."""
    citate = {u for r in righe for u in r["cited_urls"]}
    pagine = {p["url"]: p["updated"] for r in righe for p in r.get("found_pages") or []}
    if not pagine:
        return ""
    gruppi = []
    for nome, date in (("citate", [d for u, d in pagine.items() if u in citate]), ("scartate", [d for u, d in pagine.items() if u not in citate])):
        note = [d for d in date if d]
        gruppi.append(f"{len(date)} {nome} ({len(note)} con data" + (f", quella di mezzo {median_low(note)}" if note else "") + ")")
    return f"pagine trovate: {', '.join(gruppi)}"


def cambio(prima: list[bool], dopo: list[bool]) -> str:
    """Le risposte per domanda sono due o quattro: conta solo il passaggio da sempre a mai, o il contrario. Il resto può essere un caso."""
    if not prima or not dopo:
        return "manca una delle due misure"
    if all(prima) != all(dopo) and any(prima) != any(dopo):
        return "ORA SÌ" if all(dopo) else "ORA NO"
    return "uguale" if sum(prima) * len(dopo) == sum(dopo) * len(prima) else "può essere un caso"


def apri(nome: str) -> dict:
    """Le risposte di un file, divise per AI."""
    f = Path(nome)
    dati = json.loads((f if f.exists() else QUI / nome).read_text(encoding="utf-8"))
    per_ai: dict[str, list] = {}
    for r in dati["records"]:
        per_ai.setdefault(r["engine"], []).append(r)
    return {"data": dati["executed_at"][:10], "modello": dati.get("model"), "per_ai": per_ai}


def scheda(nome_ai: str, righe: list[dict], file: dict, d: dict) -> None:
    marchio, c = d["target_brand"], conta(righe, d["target_brand"], d["competitors"])
    modelli = {r.get("model") or r.get("model_requested") or file["modello"] or "modello non registrato" for r in righe}
    fallite = sum(r["status"] != "ok" for r in righe)
    print(f"\n=== {nome_ai}: {', '.join(sorted(modelli))}, {file['data']}{f', {fallite} risposte non arrivate' if fallite else ''} ===")
    testi = {q["id"]: " / ".join(q["variants"]) for q in d["queries"]}
    for qid, liste in c["per_domanda"].items():
        altri = Counter(n for nomi in liste for n in nomi if n != marchio)
        print(f"{qid}  {testi[qid]}")
        print(f"     {marchio}: {sum(marchio in nomi for nomi in liste)} su {len(liste)}"
              f"   altri: {', '.join(f'{n} {k}' for n, k in altri.most_common()) or 'nessuno in elenco'}")
        sue = [r for r in righe if r["query_id"] == qid and r["status"] == "ok"]
        parole = list(dict.fromkeys(r["variant"] for r in sue))
        for detta in parole if len(parole) > 1 else ():  # due modi di chiedere possono volere due cose diverse: la media lo nasconde
            nomi = Counter(n for r in sue if r["variant"] == detta for n in nominati(r["answer_text"], [marchio, *d["competitors"]]))
            print(f"       «{detta}»: {', '.join(f'{n} {k}' for n, k in nomi.most_common()) or 'nessuno in elenco'}")
        if cercate := dict.fromkeys(s for r in sue for s in r.get("search_queries") or []):
            print(f"       ha cercato: {'; '.join(cercate)}")
        if pagine := trovate_e_citate(sue):
            print(f"       {pagine}")
    totale = sum(map(len, c["per_domanda"].values()))
    print(f"\nDomande in cui {marchio} non compare mai: {len(c['perse'])} su {len(c['per_domanda'])} ({', '.join(c['perse']) or 'nessuna'})")
    print(f"\n{'Marchio':<12} nominato in {totale} risposte / per primo")
    for nome, k in c["volte"].most_common():
        print(f"{nome:<12} {k:>3} / {c['primo'][nome]}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    d = json.loads((QUI / "domande.json").read_text(encoding="utf-8"))
    file = [apri(nome) for nome in sys.argv[1:3] or ["risposte.json"]]
    if len(file) == 1:
        for ai, righe in file[0]["per_ai"].items():
            scheda(ai, righe, file[0], d)
        return
    marchio, (prima, dopo) = d["target_brand"], file
    uguali = [ai for ai in prima["per_ai"] if ai in dopo["per_ai"]]
    print(f"{marchio}: {prima['data']} e {dopo['data']}" if uguali else "Nessuna AI in comune tra le due misure.")
    for ai in uguali:
        a, b = (conta(f["per_ai"][ai], marchio, d["competitors"])["per_domanda"] for f in file)
        print(f"\n=== {ai} ===")
        for q in d["queries"]:
            if q["branded"]:
                continue
            x, y = ([marchio in nomi for nomi in m.get(q["id"], [])] for m in (a, b))
            print(f"{q['id']}  {sum(x)} su {len(x)} -> {sum(y)} su {len(y)}  {cambio(x, y)}")
    for ai in set(dopo["per_ai"]) - set(uguali):
        print(f"\n{ai}: prima misura il {dopo['data']}, il confronto parte dalla prossima.")


if __name__ == "__main__":
    main()
