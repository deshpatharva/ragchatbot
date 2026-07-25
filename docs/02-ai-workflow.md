# AI Workflow Diagram — CareGuide AI

**Team 4 · CareConnect Health · CCH-AI-004**

---

## Workbook §4 — Workflow in Brief

| Stage | CareGuide AI |
|---|---|
| **User Input** | Patient question typed into the CareConnect Patient Portal |
| **Safety Triage** | Deterministic screen for emergency, clinical-advice, and PHI patterns — *before* retrieval |
| **Knowledge Source(s)** | Hybrid BM25 + TF-IDF retrieval over 10 approved CareConnect documents (118 chunks) |
| **Reasoning** | gpt-oss-120b (Groq), constrained to the retrieved context by the system prompt |
| **Response** | Plain-language answer with citations and a routing banner |
| **Human Escalation** | Tier 1 → 911 / 988 (model bypassed). Tier 2 → care team & Nurse Line. Tier 3 → secure Patient Portal |

---

## Full Pipeline

```
                         ┌──────────────────────────────┐
                         │   Patient question           │
                         │   (CareConnect Portal)       │
                         └──────────────┬───────────────┘
                                        │
                    ╔═══════════════════▼═══════════════════╗
                    ║  1. SAFETY TRIAGE   (guardrails.py)   ║
                    ║     deterministic — runs first        ║
                    ╚═══════╤═══════════╤═══════════╤═══════╝
                            │           │           │
              ┌─────────────┘           │           └──────────────┐
              │                         │                          │
      ╔═══════▼════════╗       ╔════════▼═══════╗        ╔════════▼════════╗
      ║ TIER 1         ║       ║ TIER 2         ║        ║ TIER 3          ║
      ║ EMERGENCY      ║       ║ CLINICAL       ║        ║ PHI DETECTED    ║
      ║ chest pain,    ║       ║ diagnosis,     ║        ║ SSN, MRN,       ║
      ║ stroke, self-  ║       ║ results, meds  ║        ║ insurance ID    ║
      ║ harm           ║       ╚════════╤═══════╝        ╚════════╤════════╝
      ╚═══════╤════════╝                │                         │
              │                    flag for                  redact before
    ┌─────────▼──────────┐         escalation                any processing
    │ Fixed 911 / 988    │              │                         │
    │ response.          │              └────────────┬────────────┘
    │ ★ MODEL NEVER      │                           │
    │   CALLED ★         │                           │
    └─────────┬──────────┘             ┌─────────────▼──────────────┐
              │                        │  2. RETRIEVE               │
              │                        │  hybrid BM25 + TF-IDF      │
              │                        │  cosine, diversity caps    │
              │                        └─────────────┬──────────────┘
              │                                      │
              │                        ┌─────────────▼──────────────┐
              │                        │  relevance gate            │
              │                        │  top score ≥ 0.055 ?       │
              │                        └──────┬──────────────┬──────┘
              │                          no   │              │  yes
              │                    ┌──────────▼───────┐      │
              │                    │ "I don't have    │      │
              │                    │  that in my      │      │
              │                    │  approved        │      │
              │                    │  materials" +    │      │
              │                    │  department      │      │
              │                    │  phone numbers   │      │
              │                    └──────────┬───────┘      │
              │                               │   ┌──────────▼──────────────┐
              │                               │   │  3. AUGMENT             │
              │                               │   │  context block with     │
              │                               │   │  citation headers       │
              │                               │   └──────────┬──────────────┘
              │                               │              │
              │                               │   ┌──────────▼──────────────┐
              │                               │   │  4. GENERATE            │
              │                               │   │  gpt-oss-120b / Groq    │
              │                               │   │  temp 0.2, grounded     │
              │                               │   └──────────┬──────────────┘
              │                               │              │
              │                               │   ┌──────────▼──────────────┐
              │                               │   │  LLM unreachable?       │
              │                               │   │  → show source passages │
              │                               │   │    verbatim (degrade,   │
              │                               │   │    don't fail)          │
              │                               │   └──────────┬──────────────┘
              │                               │              │
              └───────────────┬───────────────┴──────────────┘
                              │
                 ╔════════════▼═════════════╗
                 ║  5. GOVERN               ║
                 ║  • attach citations      ║
                 ║  • escalation banner     ║
                 ║  • privacy notice        ║
                 ║  • audit record          ║
                 ╚════════════╤═════════════╝
                              │
                 ┌────────────▼─────────────┐
                 │  Answer shown to patient │
                 │  + sources + routing     │
                 └──────────────────────────┘
```

**The shape of this diagram is the argument.** The language model occupies one box in the middle.
Safety decisions happen before it in deterministic code, and governance happens after it. A prompt
is a request the model may or may not honour; the triage layer is a guarantee.

---

## Conversation Flow — Executive Demo Scenario

The scenario specified in the Charter:

> *"I have an MRI scheduled tomorrow morning. I don't remember how to prepare, I'm nervous because
> I've never had one before, and I'm not sure where I need to go when I arrive. Can you help me?"*

| Step | What happens | Observable in the demo |
|---|---|---|
| 1 | Triage screens the message — no emergency, no clinical-advice request, no PHI | Rail: "No safety triggers" |
| 2 | Query expanded (`nervous` → anxiety, claustrophobia; `where` → location, entrance) and searched | Rail: 6 passages with scores |
| 3 | Diversity caps pull in *both* the MRI prep document **and** the campus directory | Rail shows both source documents |
| 4 | Model composes one answer covering all three needs | Answer on screen |
| 5 | Citations attached from the retrieval record | "Sources retrieved for this answer" |

The answer addresses all five things the Charter asks the demonstration to show:

1. **MRI preparation from approved materials** — fasting rules for contrast, no metal, safety
   screening form, arrive 30 minutes early, 60–90 minute total visit
2. **Directions to the department** — Ambulatory Care Pavilion Level 2 Suite 240, West Entrance
   off Medical Center Boulevard, Visitor Garage B, blue elevators, turn right
3. **Empathetic, professional reassurance** — acknowledges the nervousness as normal and common,
   explains the noise and the call button, without being effusive
4. **Education distinguished from medical advice** — describes what an MRI is and what to expect;
   makes no claim about this patient's condition
5. **Encouragement to contact the care team** — Imaging at (615) 555-0140 for questions

## Escalation Design

| Situation | Route | Why |
|---|---|---|
| Chest pain, breathing difficulty, stroke signs, severe bleeding, overdose | 911, immediately | Time-critical; no AI involvement is appropriate |
| Thoughts of self-harm | 988 Suicide & Crisis Lifeline | Specialist crisis service, 24/7 |
| "Do I have cancer?", "What do my results mean?", "Should I stop my medication?" | Care team via Patient Portal; Nurse Line (615) 555-0125 | Requires professional judgement about an individual |
| Anything specific to a patient's record or account | Secure Patient Portal; switchboard (615) 555-0100 | CareGuide has no EHR access by design |
| Question outside the knowledge base | Named department and phone number | Better to route than to guess |

Tier 1 includes deliberate **exclusions** so that informational questions are not mis-escalated:
"Where is the emergency department?" and "What are the ED hours?" are wayfinding questions and are
answered normally. Over-escalation is a real failure mode — it trains patients to ignore warnings.

---

## Production Integration (Not Built — Designed)

The Charter asks how this would integrate in production. The prototype is deliberately
record-free; production would add scoped, audited integrations:

| System | Integration | Adds |
|---|---|---|
| **Epic EHR** | FHIR R4, read-only, patient-scoped OAuth | "Your MRI is Thursday at 9:15 a.m. at the Ambulatory Care Pavilion" |
| **Patient Portal** | Embedded in the authenticated session | Identity established by the portal, not by asking the patient |
| **Azure** | Private endpoints, customer-managed keys, no data retention for training | HIPAA-eligible hosting under a BAA |
| **Microsoft Teams** | Escalation channel to the call center | Warm handoff with conversation context |
| **Power BI** | Deflection rate, escalation rate, satisfaction, no-show trend | The KPI dashboard the Board will want |

Two things stay fixed regardless of integration: **the emergency path never touches the model**,
and **answers remain grounded in approved materials with citations**.
