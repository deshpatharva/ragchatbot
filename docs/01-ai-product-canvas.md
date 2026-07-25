# AI Product Canvas — CareGuide AI

**Team 4 · CareConnect Health · CCH-AI-004 · Residency Day 2**
Executive Sponsor: Dr. Amanda Collins, Chief Medical Officer

---

## Business Problem

CareConnect Health delivers strong clinical outcomes, but patients struggle to *navigate* the
organization around that care. Patients call repeatedly with routine administrative questions,
misunderstand appointment preparation instructions, and cannot work out which department to go to.
Clinical and call-center staff absorb the difference as administrative workload.

The cost shows up in four places the Executive Board already tracks: patient satisfaction, call
center wait times, appointment no-shows, and staff administrative hours.

## Executive Goal

Improve the patient experience while reducing administrative workload and increasing operational
efficiency — without compromising patient safety, privacy, or the role of licensed clinicians.

## Target Users

| User | What they need |
|---|---|
| **Patients** (primary) | Preparation instructions, directions, policies, plain-language explanations |
| **Family caregivers** | The same information on behalf of someone else, often under stress |
| **Scheduling staff** | Fewer repetitive calls; a consistent answer to point patients to |
| **Care coordinators** | Patients who arrive prepared and on time |
| **Call center representatives** | Deflection of routine questions so they can handle complex ones |

## Proposed AI Product

**CareGuide AI** — a patient navigation assistant in the CareConnect Patient Portal. It answers
questions about appointment preparation, department wayfinding, hospital policies, telehealth,
insurance terms, and community resources, using retrieval-augmented generation over CareConnect's
approved patient materials.

It is deliberately **not** a symptom checker, a triage tool, or a clinical decision aid.

## Primary Value Proposition

> Patients get an accurate, sourced, plain-language answer in about a second, at 2 a.m., without
> waiting on hold — and every answer is traceable to an approved CareConnect document.

Three things distinguish it from a generic chatbot:

1. **Grounded.** Answers come only from approved materials, with citations. When the knowledge
   base has no answer, it says so and names the department that does, instead of inventing a room
   number that sends a patient to the wrong building.
2. **Safety enforced in code, not in a prompt.** Emergencies bypass the language model entirely
   and return a fixed, clinically reviewed 911/988 response.
3. **Auditable.** Every answer carries its retrieval record — which passages, which scores,
   whether the model was called at all.

## Success Metrics (KPIs)

Charter targets, and how CareGuide AI moves each:

| Metric | Current | Target | Mechanism |
|---|---|---|---|
| Patient satisfaction (HCAHPS equiv.) | 81% | 91% | Immediate, accurate answers; less frustration navigating |
| Call center wait time | 11 min | 4 min | Deflects routine preparation, directions, and policy calls |
| Appointment no-show rate | 14% | 8% | Clear prep instructions; surfaces transportation and financial help |
| Staff administrative workload | 22 hrs/wk | 14 hrs/wk | Fewer repetitive questions reaching staff |

**Prototype-level measures** (what we can evidence today):

| Measure | Result |
|---|---|
| Median answer latency | ~0.9 s |
| Emergency triage accuracy | 17/17 triage cases, plus 10/10 ordinary questions not over-escalated |
| Retrieval accuracy (target section in top-k) | 18/18 |
| Answers with citations | 100% of knowledge-grounded answers |
| Hallucination on out-of-scope questions | 0 of 6 — all correctly refused |

## Responsible AI Considerations

| Principle | How it is implemented |
|---|---|
| **Transparency** | Persistent "AI assistant · not a clinician" disclosure; every answer cites its sources; the UI shows what was retrieved and whether the model ran |
| **Privacy** | No EHR access by design. SSN/MRN/insurance ID/DOB redacted before processing. Patients are told not to share identifiers and why |
| **Human oversight** | Three-tier escalation. Emergencies bypass the model; clinical questions route to the care team and Nurse Line |
| **Recognizing limits** | Refuses to diagnose, interpret results, or advise on medication. Says "I don't have that" rather than guessing |
| **Fairness & accessibility** | Plain language at a 6th–8th grade reading level; surfaces free interpretation in 200+ languages and disability accommodations; keyboard accessible, responsive, respects reduced-motion |
| **Accountability** | Full audit trail per answer; knowledge base is version-controlled with named document owners and review dates |

## Constraints Honoured (from the Charter)

- Never diagnoses illness ✔
- Never replaces licensed healthcare professionals ✔
- Clearly identifies itself as an AI assistant ✔
- Encourages emergency services for emergencies ✔
- Escalates clinical questions requiring professional judgement ✔
- Protects patient confidentiality ✔
- Provides only evidence-based educational information ✔

## Out of Scope for the Prototype

Live Epic/Patient Portal integration, multilingual responses, voice interaction, medication
reminders, and personalized data of any kind. Integration design is documented, not built.
