# Knowledge Source Plan — CareGuide AI

**Team 4 · CareConnect Health · CCH-AI-004**

---

## Sources in the Prototype

All nine knowledge sources named in the Executive Project Charter are implemented, across ten
documents. Every document carries frontmatter with a source ID, owning department, and review
date, which is what makes citation and governance possible.

| # | Knowledge Source | Document | Source ID | Owner | Reviewed |
|---|---|---|---|---|---|
| 1 | Appointment preparation instructions | `appointment_prep_imaging.md` | CCH-KB-PREP-011 | Department of Radiology | 2026-04-02 |
| 2 | Appointment preparation / reminders | `appointments_and_reminders.md` | CCH-KB-SCH-007 | Patient Access & Call Center Ops | 2026-06-08 |
| 3 | Patient education materials | `patient_education.md` | CCH-KB-EDU-003 | Clinical Education / Patient Experience | 2026-05-22 |
| 4 | Department directory | `department_directory.md` | CCH-KB-DIR-002 | Patient Experience Office | 2026-05-18 |
| 5 | Frequently asked questions | `patient_faq.md` | CCH-KB-FAQ-001 | Patient Access & Call Center Ops | 2026-06-01 |
| 6 | Visitor information | `visitor_policy.md` | CCH-KB-POL-004 | Patient Experience Office | 2026-05-30 |
| 7 | Hospital policies | `hospital_policies.md` | CCH-KB-POL-005 | Compliance & Privacy Office | 2026-06-05 |
| 8 | Insurance guidance | `insurance_billing.md` | CCH-KB-FIN-006 | Patient Financial Services | 2026-05-12 |
| 9 | Telehealth instructions | `telehealth_instructions.md` | CCH-KB-TEL-008 | Digital Health Innovation | 2026-06-10 |
| 10 | Community health resources | `community_resources.md` | CCH-KB-COM-009 | Care Coordination & Social Work | 2026-05-28 |

**Index:** 118 chunks · 1,548 vocabulary terms · builds in ~100 ms

---

## Purpose of Each Source

| Source | Purpose — what patient question it answers |
|---|---|
| Imaging & Radiology Prep | "How do I prepare for my MRI / CT / X-ray / ultrasound?" Fasting, metal, safety screening, what the scan feels like, contrast, aftercare |
| Scheduling & Reminders | "When will I be reminded? What if I miss an appointment? How early do I arrive?" Plus the barriers behind no-shows: transport, cost, time off work, language |
| Patient Education Library | "What is this test? Why am I nervous? What do these numbers mean generally?" Anxiety before procedures, imaging modalities, blood pressure ranges, fasting, when to call |
| Department Directory | "Where do I go?" Entrance, building, floor, suite, elevator colour, parking garage, hours, phone, accessibility |
| Patient FAQ | The routine call-center questions: scheduling, results timing, refills, billing, records, portal, interpreters |
| Visitor Policy | "When can I visit? Can I bring my child? Can I stay overnight?" Plus amenities, gifts, service animals |
| Hospital Policies | Patient rights, HIPAA, advance directives, non-discrimination, grievances, and CareConnect's responsible-AI principles |
| Insurance & Billing | Plans accepted, key terms in plain language, prior authorization, cost estimates, payment plans, financial assistance, surprise-billing protections |
| Telehealth Instructions | Device setup, joining, privacy on video, troubleshooting, coverage |
| Community Resources | Crisis lines, transportation, food, prescription assistance, behavioral health, support groups, caregiver help, housing, legal aid |

---

## Selection Criteria

A document was included only if it met all four:

1. **Patient-facing.** Written for patients, not for clinicians. No clinical protocols, no
   decision support, nothing that could be mistaken for medical advice.
2. **Non-clinical in nature.** Navigational, administrative, or general educational. Nothing
   patient-specific and nothing requiring professional judgement to apply.
3. **Owned.** A named department is accountable for its accuracy and review.
4. **Safe if quoted verbatim.** Since retrieval can surface any passage, every passage must be
   safe to show a patient without a clinician present.

## What Is Deliberately Excluded

| Excluded | Reason |
|---|---|
| Electronic health records | CareGuide has no PHI access by design. This is the single largest risk reduction available |
| Clinical protocols, order sets, care pathways | Written for clinicians; unsafe out of context |
| Symptom-checking or triage content | The Charter forbids diagnosis; retrieval must not be able to reach it |
| Individual test results or images | Interpretation requires a clinician who knows the patient |
| Medication dosing guidance | Prescribing is out of scope entirely |
| Staff directories and internal operations | Not patient-facing; privacy risk |
| Anything not owned and reviewed | No accountable owner means no way to keep it correct |

---

## Chunking and Retrieval Design

**Chunking.** Documents split on markdown `##` headings, so each chunk is one whole topic. Long
sections sub-split on paragraph boundaries at ~1,400 characters with 200 characters of overlap, so
a fact spanning a boundary is not lost. Every chunk keeps its document title, section heading,
source ID, category, owner, and review date — that metadata is what a citation is made of.

One deliberate detail: the document title is included in the text shown to the model, but
**excluded from the indexed text**. The title repeats in every chunk of a document, so indexing it
makes all of that document's chunks match the title's words equally and destroys discrimination
within the document.

**Retrieval.** Hybrid BM25 (0.55) + TF-IDF cosine (0.45), with a heading-coverage boost, top-k = 6.

Chosen over neural embeddings because it is fast and local — the index builds in ~100 ms with no
model download, no GPU, and no network call, so retrieval keeps working if the connection drops
mid-demo. Patient-navigation queries are also dominated by high-signal domain terms where lexical
matching is strong. The retriever is a narrow interface; a neural backend can drop in later.

**Query expansion.** Patients do not use the vocabulary the documents use. A synonym map bridges
the gap — "scan" → imaging, radiology; "nervous" → anxiety, claustrophobia; "cafeteria" → café;
"missing appointments" → no-show. Expansions carry 0.35 weight against 1.0 for the patient's own
words, because what the patient typed is evidence and an expansion is a guess. The exception:
when the patient's word appears nowhere in the corpus, its synonyms are the only bridge and
inherit full weight.

**Diversity.** At most 1 chunk per section and 4 per document. Compound questions — "how do I
prepare, *and* where do I go?" — need two different documents. Plain top-k fills every slot from
whichever document matches hardest and silently drops half the question.

---

## Governance and Maintenance

| Control | Approach |
|---|---|
| **Ownership** | Every document names an owning department in its frontmatter |
| **Review cycle** | Annual minimum; quarterly for insurance and policy content, which changes with plan years and regulation |
| **Change control** | Version-controlled in git. Content changes are reviewed by the owning department before merge |
| **Currency** | Review dates are displayed with every citation, so a stale source is visible to the patient and to auditors |
| **Accuracy** | Retrieval is traceable end to end — every answer records which passages were used and their scores |
| **Gaps** | Questions that fall below the relevance gate are logged. Recurring gaps become the content backlog |
| **Removal** | Any document can be withdrawn by deleting the file; the index rebuilds on restart with no code change |

## Production Data Sources

In production these documents would be sourced from their systems of record rather than
maintained as files: the patient education library, the Patient Portal content management system,
the enterprise policy repository, and the facilities directory. The pipeline design is unchanged —
ingest, chunk, index, cite — but ownership and review stay with the same departments named above.

## Note on Provenance

The knowledge base is **synthetic**: realistic content written for this prototype, following the
Charter's guidance that teams may simulate these resources. Phone numbers, room numbers, and
building names are invented. Clinical guidance is limited to widely published patient-education
material (MRI safety screening, F.A.S.T. stroke recognition, standard blood-pressure categories,
routine fasting intervals). No real CareConnect Health content and no real patient data was used.
