"""Fa all'AI le domande di domande.json e salva le risposte così come arrivano.

    python caso-notion/chiedi.py                      # dice solo quante domande farebbe
    python caso-notion/chiedi.py --invia nuove.json   # le fa davvero: serve OPENAI_API_KEY e si paga OpenAI

È lo script del caso Notion, estratto dal programma completo. Usa solo la libreria standard di Python.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

QUI = Path(__file__).parent
VOLTE = 2  # la stessa domanda può avere risposte diverse


def leggi(dati: dict) -> tuple[str, list[str], int]:
    """Dalla risposta di OpenAI: il testo, i link citati e quante ricerche web ha fatto."""
    testo, link, ricerche = "", [], 0
    for pezzo in dati.get("output", []):
        if pezzo.get("type") == "web_search_call" and (pezzo.get("action") or {}).get("type", "search") == "search":
            ricerche += 1
        for parte in pezzo.get("content") or []:
            if parte.get("type") == "output_text":
                testo += parte.get("text", "")
                link += [n["url"] for n in parte.get("annotations") or [] if n.get("url")]
    return testo, list(dict.fromkeys(link)), ricerche


def in_breve(errore: Exception) -> str:
    """Tipo e codice, mai il messaggio: con una chiave incollata male il messaggio la contiene, e finirebbe nel file."""
    return f"{type(errore).__name__} {getattr(errore, 'code', '')}".strip()


def chiedi(domanda: str) -> tuple[str, list[str], int]:
    # tool_choice "required": deve cercare sul web, altrimenti risponde a memoria
    corpo = {"model": "gpt-4o-mini", "tools": [{"type": "web_search"}], "tool_choice": "required", "input": domanda}
    richiesta = urllib.request.Request(
        "https://api.openai.com/v1/responses", json.dumps(corpo).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ['OPENAI_API_KEY'].strip()}"})
    with urllib.request.urlopen(richiesta, timeout=90) as risposta:
        return leggi(json.load(risposta))


def main() -> None:
    domande = json.loads((QUI / "domande.json").read_text(encoding="utf-8"))["queries"]
    da_fare = [(d, testo, volta) for d in domande for testo in d["variants"] for volta in range(1, VOLTE + 1)]
    if sys.argv[1:2] != ["--invia"] or len(sys.argv) != 3:
        print(f"{len(da_fare)} richieste a OpenAI. Per farle davvero: --invia nuove.json")
        return
    if not os.environ.get("OPENAI_API_KEY", "").strip():
        sys.exit("Manca OPENAI_API_KEY.")
    uscita = Path(sys.argv[2])
    if uscita.exists():
        sys.exit(f"{uscita} esiste già: non lo sovrascrivo.")
    righe = []
    for d, testo, volta in da_fare:
        riga = {"query_id": d["id"], "variant": testo, "branded": d["branded"], "engine": "openai", "run_index": volta}
        try:
            risposta, link, ricerche = chiedi(testo)
            riga |= {"status": "ok", "answer_text": risposta, "cited_urls": link, "web_searches": ricerche}
        except (OSError, ValueError) as errore:  # una domanda fallita non conta come "non nominato"
            riga |= {"status": "error", "error": in_breve(errore), "answer_text": "", "cited_urls": []}
        righe.append(riga)
        print(d["id"], volta, riga["status"])
    uscita.write_text(json.dumps({"executed_at": datetime.now(timezone.utc).isoformat(), "records": righe},
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
