# AI Visibility Audit

🇮🇹 **Un cliente chiede all'AI quale fornitore scegliere. Nomina te o un concorrente?** Questo progetto lo misura e dice che cosa sistemare. [Apri la pagina in italiano](https://errer441122.github.io/ai-visibility-audit-geo/?lang=it)

**A buyer asks AI which supplier to choose. Does it name you or a competitor?** This project measures it and says what to fix. [Open the page](https://errer441122.github.io/ai-visibility-audit-geo/)

[![La pagina del progetto: alla domanda sul miglior software per gestire progetti l'AI nomina cinque concorrenti e mai Notion](assets/page.png)](https://errer441122.github.io/ai-visibility-audit-geo/?lang=it)

## Che cosa fa

| Domanda | Che cosa ottieni |
| --- | --- |
| L'AI riesce a leggere il tuo sito? | Le pagine che non vede e il motivo |
| Chi viene nominato? | Tu e i concorrenti, domanda per domanda |
| Da dove prende la risposta? | Le pagine che contano, e se su di te dicono il vero |
| Che cosa faccio lunedì? | Al massimo tre cose, con i testi pronti da controllare |

**Per chi:** marketing e vendite di aziende B2B i cui clienti confrontano i fornitori prima di chiamare.
**Chi decide:** sempre una persona. Il programma non scrive a nessuno e non pubblica niente.

## Un esempio vero

Dati pubblici, 8 dicembre 2026, modello `gpt-4o-mini` di OpenAI con ricerca sul web. In tre domande su cinque l'AI non consiglia mai Notion. Ogni volta il motivo è diverso, e quindi anche il rimedio:

| Il motivo più probabile | Il rimedio |
| --- | --- |
| Non è nella classifica di TechRadar che l'AI cita | Un'email all'autore, già scritta |
| È nono su undici nella classifica di un concorrente | Una risposta sul proprio sito |
| La sua guida è ferma al 2023; delle 9 pagine con una data citate dall'AI, 7 sono state aggiornate da settembre 2026 in poi | Tre aggiunte a quella guida |

L'esempio non è stato fatto per Notion, né con Notion.

## Che cosa non promette

Nessuno può garantire che l'AI faccia il tuo nome, e nessuna AI pubblica quante volte viene fatta una domanda. Si sistemano le pagine, si rifanno le stesse domande e si guarda che cosa è cambiato.

## Rifai il conto

Nella cartella [`caso-notion`](caso-notion) ci sono le [16 risposte dell'AI](caso-notion/risposte.json) così come sono arrivate l'8 dicembre 2026, e gli script che fanno le domande e contano i nomi. Basta Python, senza installare niente e senza chiavi:

```bash
python caso-notion/conta.py    # chi viene nominato, domanda per domanda
python caso-notion/prova.py    # controlla che i numeri tornino
```

**Le parole contano.** A «come centralizzare le informazioni del team» l'AI risponde soprattutto con Confluence e Asana. A «strumento per raccogliere documenti e procedure interne» solo con SharePoint. Sono due bisogni diversi, e lo script li mostra separati.

Due risposte restano fuori dal conto, perché la domanda conteneva già il nome Notion. È una sola AI in un solo giorno: basta per mostrare come si conta, non per fare una classifica di questi programmi.

## Quale AI risponde, e la prossima misura

| AI | Modello | A che punto è |
| --- | --- | --- |
| OpenAI | `gpt-4o-mini` | misurato l'8 dicembre 2026; OpenAI lo spegne il 14 gennaio 2027 |
| OpenAI | `gpt-6-luna` | pronto: è il modello che OpenAI indica al suo posto |
| Perplexity | `perplexity/sonar` | pronto, ancora da misurare |
| Gemini | `google/gemini-3.8-flash` | pronto, ancora da misurare |

Le stesse domande si rifanno dopo un mese, prima che il primo modello sparisca. Quel giorno rispondono tutti e quattro, così il confronto può continuare:

```bash
python caso-notion/chiedi.py --invia gennaio.json                 # chiede le chiavi e fa 16 domande a testa: in tutto meno di un euro
python caso-notion/conta.py caso-notion/risposte.json gennaio.json   # che cosa è cambiato
```

- **Il modello che ha risposto resta scritto** accanto a ogni risposta, anche se è diverso da quello chiesto.
- **Si dice «è cambiato» solo se Notion passa da mai a sempre, o il contrario.** Con due o quattro risposte per domanda, il resto può essere un caso.
- **Gemini cerca con il motore di Perplexity, non con Google:** le condizioni di Google vietano di salvare e contare le risposte ottenute con la sua ricerca.
- **Dalla prossima misura si salva anche che cosa l'AI ha cercato** e, per Perplexity e Gemini, le pagine trovate ma non citate, con la data.
- **Si interrogano i modelli, non le app:** nelle app contano anche [memoria, istruzioni personali e luogo](https://help.openai.com/en/articles/20001763-chatgpt-search-recommendation-ranking-and-personalization). Qui ogni domanda parte da zero e il luogo non è impostato.

**Che cosa resta privato:** il prodotto completo, cioè come si trovano il motivo e il rimedio e come si preparano i testi. Lo mostro dal vivo in un colloquio o in una chiamata: [scrivimi su LinkedIn](https://www.linkedin.com/in/riccardo-capanna-039a43415/).

*The [`caso-notion`](caso-notion) folder holds the 16 raw answers (OpenAI `gpt-4o-mini`, 8 December 2026) and the scripts that ask OpenAI, Perplexity and Gemini and compare two dates. The full product is private; I am happy to show it live.*

© 2026 Riccardo Capanna. Tutti i diritti riservati; script e risposte del caso si possono scaricare ed eseguire per rifare il conto. Il carattere Archivo ha la sua [licenza](docs/fonts/OFL-Archivo.txt).
