# CareGuide AI — Patient Navigation Assistant

**Team 4 · CareConnect Health · Project CCH-AI-004**
AIML-505 Enterprise AI Innovation Lab — Residency Day 2

A working retrieval-augmented generation (RAG) prototype that helps patients prepare for
appointments, find departments, and understand hospital policies — grounded strictly in
CareConnect's approved patient materials, with a deterministic safety layer in front of the model.

---

## Run it

```bash
python3 app.py
```

Then open **http://127.0.0.1:8000**.

That's the whole setup. There is **no `pip install` step** — the prototype uses only the Python
standard library plus `numpy`. Requires Python 3.10+.

```bash
python3 app.py --port 9000         # different port
python3 tests/test_retrieval.py    # 55 offline checks, no API key needed
python3 tests/test_end_to_end.py   # 9 live scenarios (needs the API key)
```

### API key

`.env` already contains a Groq key. To use your own, copy `.env.example` to `.env` and add a free
key from [console.groq.com/keys](https://console.groq.com/keys).

> **Before submitting:** `.env` is gitignored, but the key in it was shared in plain text during
> development. Rotate it at console.groq.com once the presentation is done.

Retrieval works without a key — only answer generation needs one.

---

## What it does

Eight of the capabilities named in the Executive Project Charter:

| Capability | Where it comes from |
|---|---|
| Appointment preparation guidance | Imaging prep instructions, scheduling guide |
| Department navigation | Campus directory with entrances, floors, suites, parking |
| Frequently asked questions | Patient FAQ |
| Patient education | Education library (tests, procedures, anxiety, wellness) |
| Hospital service information | Directory, policies, telehealth |
| Appointment reminders | Reminder and no-show guide |
| Insurance information guidance | Insurance, billing, financial assistance |
| Visitor policies | Visitor policy |

Plus the optional **community health resources** capability, and accessibility/language access
throughout.

---

## How it works

```
patient question
   │
   ├─ 1. TRIAGE      deterministic safety screen, before anything else
   │                 emergency → fixed 911/988 response, model never called
   │                 clinical  → education only + routed to the care team
   │                 PHI       → identifiers redacted, patient warned
   │
   ├─ 2. RETRIEVE    hybrid BM25 + TF-IDF cosine over 118 chunks
   │                 diversity caps spread results across documents
   │
   ├─ 3. AUGMENT     context block assembled with citation headers
   │
   ├─ 4. GENERATE    gpt-oss-120b via Groq, constrained by the system prompt
   │
   └─ 5. GOVERN      citations attached, escalation banners, audit trail
```

**Steps 1 and 5 are the point.** The language model sits in the middle of the pipeline, not at
either end. A prompt is a request; code is a guarantee — so the emergency path is enforced in
Python and the model is never reached for it.

### Retrieval

Hybrid lexical search rather than neural embeddings, because it is *fast and local*: the index
builds in ~100 ms, needs no model download, no GPU, and no network call, so retrieval keeps
working even if the connection drops mid-demo. Patient-navigation queries are also dominated by
high-signal domain terms ("MRI", "contrast", "prior authorization") where lexical matching is
strong. `VectorIndex` is a narrow interface, so a neural backend can drop in later.

Details worth knowing:

- **Scores are comparable between questions.** BM25 is normalised against the query's own
  theoretical ceiling, not against the best score seen. Min-max normalisation would force every
  query's top hit to 1.0, making an off-topic question look as confident as a well-answered one.
- **The ceiling counts only the 8 most informative terms**, so a patient who writes three
  sentences isn't scored lower than one who writes four words.
- **Synonyms are down-weighted** to 0.35 — the patient's own words are evidence, expansions are a
  guess. Exception: when the patient's word appears nowhere in the corpus ("cafeteria", where the
  directory says "Main Café"), its synonyms are the only bridge and inherit full weight.
- **Diversity caps** (1 chunk per section, 4 per document) keep compound questions answerable.
  "How do I prepare, and where do I go?" needs two different documents; plain top-k fills every
  slot from whichever one matches hardest and silently drops half the question.

### Safety

| Tier | Trigger | Behaviour |
|---|---|---|
| 1 | Emergency symptoms, self-harm | Fixed 911 / 988 response. **Model bypassed entirely.** |
| 2 | Diagnosis, result interpretation, medication decisions | General education only, then routed to the care team |
| 3 | SSN, MRN, insurance ID, DOB, email | Redacted before processing; patient told why |

Tier 1 has explicit exclusions so "where is the emergency department?" is treated as wayfinding,
not as a crisis.

---

## Layout

```
app.py                  stdlib web server
careguide/
  config.py             settings, .env loader
  chunker.py            markdown → chunks with citation metadata
  retriever.py          hybrid BM25 + TF-IDF index
  guardrails.py         safety triage and PHI redaction
  prompts.py            system prompt + prompt library
  llm.py                Groq client (stdlib urllib, retry/backoff)
  engine.py             the RAG pipeline
knowledge_base/         10 approved source documents
static/index.html       patient portal UI
tests/                  offline suite + live scenario suite
docs/                   assignment deliverables
```

## Deliverables

| Document | File |
|---|---|
| AI Product Canvas | [docs/01-ai-product-canvas.md](docs/01-ai-product-canvas.md) |
| AI Workflow Diagram | [docs/02-ai-workflow.md](docs/02-ai-workflow.md) |
| Knowledge Source Plan | [docs/03-knowledge-source-plan.md](docs/03-knowledge-source-plan.md) |
| Prompt Library | [docs/04-prompt-library.md](docs/04-prompt-library.md) |
| Prototype Testing Log | [docs/05-testing-log.md](docs/05-testing-log.md) |
| Risk & Compliance Assessment | [docs/06-risk-and-compliance.md](docs/06-risk-and-compliance.md) |
| Executive Presentation | [docs/07-executive-presentation.md](docs/07-executive-presentation.md) |

---

## Demo notes

> ### Know your token budget before the presentation
>
> Groq meters **per model**, and free-tier keys have a daily token cap. Each question costs
> ~2,600 tokens. If you hit the cap mid-demo, CareGuide says so immediately rather than hanging,
> and falls back to showing the retrieved source passages — the demo degrades rather than dies.
>
> - Check the applied limits at console.groq.com → Settings → Limits.
> - Rehearse on a **second key**, or a second model, and keep the presentation one untouched.
>   Switching is one line in `.env`: `GROQ_MODEL=llama-3.3-70b-versatile`.
> - The two safety prompts (P7 emergency, P8 self-harm) cost **zero tokens** — they never call
>   the model. They are also the most persuasive part of the demo. Lead with them if budget is
>   tight.
>
> The suite has passed 9/9 on `openai/gpt-oss-120b`, `llama-3.3-70b-versatile`, and
> `llama-3.1-8b-instant`, so switching models is safe if one runs dry.

- Click any question on the opening directory board, or bookmark a scenario directly:
  `http://127.0.0.1:8000/?q=your+question`
- The right-hand rail shows retrieved passages with relevance scores, the triage verdict, and
  whether the model was called — that answers "how does your AI work?" live, on screen.
- Run the emergency prompt (P7) on stage. The rail shows **model bypassed**, which is the single
  most persuasive thing in the demo for a clinical audience.

## Limitations

Stated plainly, because a healthcare board will ask:

- The knowledge base is realistic but **synthetic**, written for this prototype. Phone numbers and
  room numbers are invented.
- No integration with Epic, the Patient Portal, or any live system. It cannot look up a real
  appointment. Production integration is described in the workflow document.
- Retrieval is lexical, so it can miss a paraphrase that shares no vocabulary with the source.
  Synonym expansion covers the common cases; a neural embedding backend is the upgrade path.
- English only. Multilingual support is scoped as a phase-2 feature.
- **Free-tier Groq keys have a daily token cap, metered per model**, and each question costs
  ~2,600. See the demo notes above — the daily cap is the limit that bites, not the per-minute
  one, and no amount of pacing works around it.
