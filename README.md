🇮🇹 [Leggi in italiano](README.it.md)

# AI Visibility Audit

**A buyer asks AI which supplier to choose. Does it name you or a competitor?** This project measures it and says what to fix. [Open the page](https://errer441122.github.io/ai-visibility-audit-geo/?lang=en)

[![The project page: asked for the best project management software, AI names five competitors and never Notion](assets/page-en.png)](https://errer441122.github.io/ai-visibility-audit-geo/?lang=en)

## What it does

| Question | What you get |
| --- | --- |
| Can AI read your website? | The pages it cannot see, and why |
| Who gets named? | You and your competitors, question by question |
| Where does the answer come from? | The pages that matter, and whether what they say about you is true |
| What do I do on Monday? | Three things at most, with draft texts ready to check |

**Who it is for:** marketing and sales teams in B2B companies whose customers compare suppliers before they call.
**Who decides:** always a person. The program writes to nobody and publishes nothing.

## A real example

Public data, 8 December 2026, OpenAI's `gpt-4o-mini` model with web search. In three questions out of five, AI never recommends Notion. The reason is different each time, and so is the fix:

| Most likely reason | Fix |
| --- | --- |
| It is missing from the TechRadar ranking that AI cites | An email to the author, already drafted |
| It is ninth out of eleven in a competitor's ranking | An answer on its own website |
| Its guide stopped in 2023; of the 9 dated pages AI cites, 7 were updated in September 2026 or later | Three additions to that guide |

This example was not made for Notion, or with Notion.

## What it does not promise

Nobody can guarantee that AI will name you, and no AI publishes how often a question is asked. You fix the pages, ask the same questions again and look at what changed.

## Redo the count

The [`caso-notion`](caso-notion) folder holds the [16 AI answers](caso-notion/risposte.json) exactly as they arrived on 8 December 2026, and the scripts that ask the questions and count the names. The questions were asked in Italian. All you need is Python: nothing to install, no keys.

```bash
python caso-notion/conta.py    # who gets named, question by question
python caso-notion/prova.py    # checks that the numbers add up
```

**Wording matters.** Asked how to bring a team's information together in one place, AI mostly answers Confluence and Asana. Asked for a tool to collect internal documents and procedures, it answers only SharePoint. These are two different needs, and the script shows them separately.

Two answers are left out of the count, because the question already contained the name Notion. This is one AI on one day: enough to show how the counting works, not to rank these products.

## Which AI answers, and the next measurement

| AI | Model | Status |
| --- | --- | --- |
| OpenAI | `gpt-4o-mini` | measured on 8 December 2026; OpenAI switches it off on 14 January 2027 |
| OpenAI | `gpt-6-luna` | ready: it is the replacement OpenAI suggests |
| Perplexity | `perplexity/sonar` | ready, not measured yet |
| Gemini | `google/gemini-3.8-flash` | ready, not measured yet |

The same questions are asked again after a month, before the first model disappears. On that day all four answer, so the comparison can go on:

```bash
python caso-notion/chiedi.py --invia gennaio.json                 # asks for the keys, then 16 questions each: less than one euro in total
python caso-notion/conta.py caso-notion/risposte.json gennaio.json   # what changed
```

- **The model that answered is written down** next to every answer, even when it is not the one requested.
- **It says "changed" only if Notion goes from never to always, or the other way round.** With two or four answers per question, anything else can be chance.
- **Gemini searches with Perplexity's engine, not with Google:** Google's terms do not allow saving and counting answers obtained with its search.
- **From the next measurement it also saves what AI searched for** and, for Perplexity and Gemini, the pages found but not cited, with their dates.
- **It asks the models, not the apps:** in the apps, [memory, personal instructions and location](https://help.openai.com/en/articles/20001763-chatgpt-search-recommendation-ranking-and-personalization) also count. Here every question starts from zero, with no location set.

**What stays private:** the full product, meaning how the reason and the fix are found and how the texts are prepared. I show it live in an interview or a call: [message me on LinkedIn](https://www.linkedin.com/in/riccardo-capanna-039a43415/).

© 2026 Riccardo Capanna. All rights reserved; the scripts and answers of the case can be downloaded and run to redo the count. The Archivo typeface has its own [licence](docs/fonts/OFL-Archivo.txt).
