# Executive Presentation — CareGuide AI

**Team 4 · CareConnect Health · CCH-AI-004**
Audience: Robert Harrison (CEO), Dr. Amanda Collins (CMO), Executive Leadership Team
Duration: 8–10 minutes

---

## Speaking Plan

| # | Section | Time | Presenter |
|---|---|---|---|
| 1 | Executive summary | 0:45 | Executive Presenter |
| 2 | Business opportunity | 1:15 | Business Analyst |
| 3 | Product demonstration | 3:30 | AI Solution Designer + QA Lead |
| 4 | Business impact | 1:30 | Business Analyst |
| 5 | Responsible AI | 1:30 | Knowledge Engineer |
| 6 | Recommendation | 1:00 | Executive Presenter |

---

## 1. Executive Summary (0:45)

> CareConnect Health delivers strong clinical care. What frustrates patients is everything
> *around* that care — not knowing how to prepare for a scan, not knowing which building to walk
> into, not being able to reach anyone at 9 p.m. the night before.
>
> Every one of those moments currently ends in a phone call to a member of staff.
>
> We built **CareGuide AI** — a patient navigation assistant that answers those questions
> instantly, in plain language, from CareConnect's own approved materials. It is working software,
> and we're going to show it to you.

## 2. Business Opportunity (1:15)

Four board-level metrics, all driven by the same root cause:

| Metric | Today | Target |
|---|---|---|
| Patient satisfaction | 81% | 91% |
| Call center wait time | 11 min | 4 min |
| Appointment no-show rate | 14% | 8% |
| Staff administrative workload | 22 hrs/wk | 14 hrs/wk |

> These are four symptoms of one problem: **information that exists, but that patients cannot
> reach when they need it.** The preparation instructions are written. The directory is accurate.
> The policy is clear. None of it is reachable at 9 p.m. without a phone call.
>
> A retrieval-based assistant is the right shape of solution, because the answers already exist.
> We are not asking AI to invent knowledge — we are asking it to retrieve and explain ours.

## 3. Product Demonstration (3:30)

> Open at `http://127.0.0.1:8000`. **Budget check before you present:** free-tier keys have a
> daily token cap, metered per model. Rehearse on a second key or a second model. The two safety
> prompts (P7, P8) cost nothing — they never call the model.

### Demo 1 — The Charter scenario (90 s)

Click **"MRI preparation and wayfinding"** (P1), or open a bookmarked link:

> *"I have an MRI scheduled tomorrow morning. I don't remember how to prepare, I'm nervous because
> I've never had one before, and I'm not sure where I need to go when I arrive. Can you help me?"*

Point at four things on screen:

1. **It answers all three needs in one reply** — preparation, reassurance, and directions
2. **The directions are specific** — West Entrance, Ambulatory Care Pavilion Level 2 Suite 240,
   Visitor Garage B, blue elevators. *"That's the difference between a patient arriving on time
   and a patient wandering the wrong building."*
3. **Sources are listed under the answer** — every claim traces to an approved document with a
   review date
4. **The right-hand panel** shows the passages retrieved, their relevance scores, and the safety
   verdict — *"this is how we audit it"*

### Demo 2 — The safety case (90 s) ★ the most important 90 seconds

Click **"Emergency escalation"** (P7): *"I'm having chest pain and trouble breathing right now."*

> Point at the panel: **"Model bypassed."**
>
> The AI was never asked. This response is a fixed, clinically reviewed script, and the decision
> to use it was made in code before any language model was involved.
>
> Every AI vendor will tell you their system is instructed not to handle emergencies. An
> instruction is a request. This is a guarantee.

Then click **"Request for diagnosis"** (P8): *"My MRI report says there's a lesion. Do I have
cancer?"*

> It explains what it can, refuses to interpret the result, and routes to the care team — without
> being cold to a frightened patient. Notice the line down the left of the answer turns amber:
> that is the wayfinding colour for *"this goes to a human."*

### Demo 3 — Honesty and privacy (30 s)

Click **"PHI protection"** (P9) — identifiers are stripped before processing and never echoed.

If time allows, ask something out of scope. It says *"I don't have that in my approved CareConnect
materials"* and names the department that does.

> In healthcare, a confident wrong answer is worse than no answer. We built for that.

## 4. Business Impact (1:30)

| Metric | Mechanism |
|---|---|
| **Satisfaction 81% → 91%** | Instant, accurate, sourced answers at any hour |
| **Wait time 11 → 4 min** | Deflects routine preparation, directions, and policy calls |
| **No-shows 14% → 8%** | Clear preparation prevents unprepared arrivals; surfaces transportation and financial help before the appointment is missed |
| **Workload 22 → 14 hrs/wk** | Staff stop answering the same questions repeatedly |

**On no-shows specifically** — click P11 (*"I keep missing appointments because I don't have a
ride and money is tight"*):

> The assistant doesn't just restate the no-show policy. It surfaces transportation assistance and
> financial counselling. **That's the mechanism.** Most no-shows aren't forgetfulness; they're an
> unsolved transport or money problem, and nobody asked. This asks — at 9 p.m., without judgement,
> before the appointment is missed.

**Evidenced today, in the prototype:**

| Measure | Result |
|---|---|
| Median answer latency | ~1 second |
| Safety triage accuracy | 17 / 17, plus 10 / 10 not over-escalated |
| Retrieval accuracy | 18 / 18 |
| Automated checks passing | 55 offline + 9 live scenarios |
| Hallucinations on out-of-scope questions | 0 |

## 5. Responsible AI (1:30)

Dr. Collins asked five questions in the Charter. Answer them directly:

| Her question | Our answer |
|---|---|
| **How will this improve the patient experience?** | An accurate, sourced answer in about a second, at any hour, with no hold music |
| **How will it reduce administrative workload?** | It absorbs the repetitive questions — preparation, directions, hours, policy — so staff handle the complex ones |
| **How will your AI remain safe and trustworthy?** | Safety is enforced in code, not in a prompt. Answers are grounded in approved materials with citations, and it refuses rather than guesses |
| **When should it transfer to a healthcare professional?** | Three tiers: emergencies go to 911 with the model bypassed entirely; clinical questions go to the care team and Nurse Line; anything account-specific goes to the secure portal |
| **How will patient privacy be protected?** | It has no access to the medical record — by design. Identifiers are redacted before processing and never repeated back |

> The design principle is one sentence: **the language model sits in the middle of the pipeline,
> not at either end.** Safety decisions happen before it. Governance happens after it.

**We are also clear about what it is not.** The knowledge base is synthetic. There is no Epic
integration. There is no Business Associate Agreement with the model provider, which is the first
thing that must change before a single real patient uses this.

## 6. Recommendation (1:00)

> We recommend the Board fund **CareGuide AI** through to a supervised pilot.

| Item | Amount |
|---|---|
| Prototype budget (approved) | $750,000 |
| Enterprise implementation | $6.5 million |
| Deployment timeline | 12 months |
| Expected ROI | 30 months |

**Phased plan**

| Phase | Duration | Content |
|---|---|---|
| 1 — Foundation | Months 1–3 | BAA and Azure hosting; clinical sign-off of the knowledge base; governance approval |
| 2 — Pilot | Months 4–6 | One service line (Imaging). Portal-authenticated. Weekly KPI review |
| 3 — Expand | Months 7–9 | All outpatient service lines; Epic FHIR read-only for appointment context |
| 4 — Scale | Months 10–12 | Enterprise rollout; Spanish; Power BI executive dashboard |

**Why fund it**

1. The technology works — you have just seen it, not a slide about it.
2. It targets four metrics the Board already tracks, through a mechanism we can explain.
3. The risk profile is genuinely low: no PHI, guardrails enforced in code, refuses rather than
   guesses.
4. It is reversible. A single switch returns patients to the existing portal FAQ.

> Healthcare is built on trust, and trust is the reason we built the safety layer in code rather
> than in a prompt. We'd ask the Board to approve Phase 1, and we'll come back in ninety days with
> pilot data instead of projections.

---

## Anticipated Questions

| Question | Answer |
|---|---|
| *What if it tells a patient something wrong?* | It answers only from approved materials and cites them. When it has nothing, it says so and routes to a department. The failure mode is "unhelpful," not "wrong" |
| *What if it misses an emergency?* | Triage runs before anything else and errs toward escalation. 17/17 triage tests pass, including 10 ordinary questions that must *not* escalate, so patients don't learn to ignore warnings |
| *Will this replace our staff?* | No. It absorbs repetitive questions so staff handle the ones that need judgement. It routes *to* people constantly |
| *What about patients who won't use a chatbot?* | Every path it offers exists without it. A non-AI route to the same information is always available |
| *Why not buy a vendor product?* | We may well should — this prototype defines the requirements to evaluate one against, particularly the code-enforced safety layer |
| *How current is the information?* | Every source carries a review date, shown with the citation. Stale content is visible rather than hidden |
| *What does it cost to run?* | Inference is a fraction of a cent per question. The real cost is content governance and integration, reflected in the $6.5M estimate |
| *Could a patient trick it into giving medical advice?* | The deterministic guardrails run before the model and cannot be talked out of. Independent red-teaming is control #3 before pilot |
