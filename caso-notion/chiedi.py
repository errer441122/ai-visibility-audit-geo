"""Fa a quattro AI le domande di domande.json e salva le risposte così come arrivano.

    python caso-notion/chiedi.py                      # dice solo quante domande farebbe, e a chi
    python caso-notion/chiedi.py --invia nuove.json   # le fa davvero: si pagano OpenAI e Perplexity

Le chiavi le chiede lui, senza mostrarle e senza salvarle (oppure le legge da OPENAI_API_KEY e PERPLEXITY_API_KEY).
Invio a vuoto: salta quel servizio.

È lo script del caso Notion, estratto dal programma completo. Usa solo la libreria standard di Python.
"""
import getpass
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

QUI = Path(__file__).parent
VOLTE = 2  # la stessa domanda può avere risposte diverse
OPENAI = ("https://api.openai.com/v1/responses", "OPENAI_API_KEY")
PERPLEXITY = ("https://api.perplexity.ai/v1/agent", "PERPLEXITY_API_KEY")
AI = {
    "openai": ("gpt-4o-mini", *OPENAI),          # quella dell'8 dicembre 2026. OpenAI la spegne il 14 gennaio 2027
    "openai-nuovo": ("gpt-6-luna", *OPENAI),     # quella che OpenAI indica al suo posto: da qui si va avanti
    "perplexity": ("perplexity/sonar", *PERPLEXITY),
    # Gemini cerca con il motore di Perplexity: con la ricerca di Google le condizioni di Google vietano di salvare e contare le risposte
    "gemini": ("google/gemini-3.8-flash", *PERPLEXITY),
}


def leggi(dati: dict) -> tuple[str, list[str], int]:
    """Il testo, i link citati e quante ricerche web ha fatto. OpenAI mette i link accanto al testo, Perplexity un numero: [web:2]."""
    testo, link, ricerche, trovate = "", [], 0, {}
    for pezzo in dati.get("output", []):
        if pezzo.get("type") == "web_search_call" and (pezzo.get("action") or {}).get("type", "search") == "search":
            ricerche += 1
        if pezzo.get("type") == "search_results":
            ricerche += len(pezzo.get("queries") or [1])
            trovate |= {str(r["id"]): r["url"] for r in pezzo.get("results") or [] if r.get("url")}
        for parte in pezzo.get("content") or []:
            if parte.get("type") == "output_text":
                testo += parte.get("text", "")
                link += [n["url"] for n in parte.get("annotations") or [] if n.get("url")]
    link += [trovate[n] for n in re.findall(r"\[(?:web:)?(\d+)\]", testo) if n in trovate]
    return testo, list(dict.fromkeys(link)), ricerche


def cercato(dati: dict) -> tuple[list[str], list[dict]]:
    """Che cosa ha scritto l'AI nella ricerca, e le pagine trovate, citate o no. Le pagine le elenca solo Perplexity (anche per Gemini)."""
    ricerche, pagine = [], []
    for pezzo in dati.get("output", []):
        azione = pezzo.get("action") or {}
        ricerche += pezzo.get("queries") or azione.get("queries") or [azione.get("query")]
        if pezzo.get("type") == "search_results":
            pagine += [{"url": r["url"], "title": r.get("title") or "", "updated": (r.get("last_updated") or r.get("date") or "")[:10]}
                       for r in pezzo.get("results") or [] if r.get("url")]
    return list(dict.fromkeys(r for r in ricerche if r)), pagine


def in_breve(errore: Exception) -> str:
    """Tipo e codice, mai il messaggio: con una chiave incollata male il messaggio la contiene, e finirebbe nel file."""
    return f"{type(errore).__name__} {getattr(errore, 'code', '')}".strip()


def chiedi(ai: str, domanda: str) -> dict:
    modello, indirizzo, chiave = AI[ai]
    # tool_choice "required": deve cercare sul web, altrimenti risponde a memoria
    corpo = {"model": modello, "tools": [{"type": "web_search"}], "tool_choice": "required", "input": domanda}
    richiesta = urllib.request.Request(
        indirizzo, json.dumps(corpo).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ[chiave].strip()}"})
    with urllib.request.urlopen(richiesta, timeout=90) as risposta:
        return json.load(risposta)


def riga_di(ai: str, dati: dict) -> dict:
    """Che cosa si salva. Una risposta data a memoria, senza cercare, non si conta: non è la stessa misura."""
    testo, link, ricerche = leggi(dati)
    scritte, trovate = cercato(dati)
    esito = {"status": "ok"} if testo and ricerche else {"status": "error", "error": "nessuna ricerca web" if testo else "risposta vuota"}
    return {"model_requested": AI[ai][0], "model": dati.get("model"), **esito, "answer_text": testo, "cited_urls": link, "web_searches": ricerche,
            "search_queries": scritte, "found_pages": trovate, "asked_from": None}  # nessun luogo impostato, come a dicembre


def main() -> None:
    domande = json.loads((QUI / "domande.json").read_text(encoding="utf-8"))["queries"]
    una = [(d, testo, volta) for d in domande for testo in d["variants"] for volta in range(1, VOLTE + 1)]
    if sys.argv[1:2] != ["--invia"] or len(sys.argv) != 3:
        print(f"{len(una)} richieste a testa a {', '.join(m for m, *_ in AI.values())}. Per farle davvero: --invia nuove.json")
        return
    uscita = Path(sys.argv[2])
    if uscita.exists():
        sys.exit(f"{uscita} esiste già: non lo sovrascrivo.")
    for chiave in dict.fromkeys(c for _, _, c in AI.values()):
        if not os.environ.get(chiave, "").strip():
            os.environ[chiave] = getpass.getpass(f"{chiave} (non si vede mentre la incolli; Invio per saltare): ")
    da_fare = [(ai, *x) for ai, (_, _, chiave) in AI.items() if os.environ[chiave].strip() for x in una]
    if not da_fare:
        sys.exit("Nessuna chiave: non ho chiesto niente.")
    righe = []
    for ai, d, testo, volta in da_fare:
        riga = {"query_id": d["id"], "variant": testo, "branded": d["branded"], "engine": ai, "run_index": volta}
        try:
            riga |= riga_di(ai, chiedi(ai, testo))
        except (OSError, ValueError) as errore:  # una domanda fallita non conta come "non nominato"
            riga |= {"model_requested": AI[ai][0], "status": "error", "error": in_breve(errore), "answer_text": "", "cited_urls": []}
        righe.append(riga)
        print(ai, d["id"], volta, riga["status"], riga.get("error", ""))
        # si salva a ogni risposta: sono già pagate, e se si interrompe non si perdono
        uscita.write_text(json.dumps({"executed_at": datetime.now(timezone.utc).isoformat(), "records": righe},
                                     ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
