# Risk and Compliance Assessment — CareGuide AI

**Team 4 · CareConnect Health · CCH-AI-004**
Prepared for: Dr. Amanda Collins, CMO · Compliance & Privacy Office

---

## Summary

CareGuide AI is a patient-facing navigation assistant with **no access to protected health
information**. That single architectural decision removes the majority of the risk surface a
healthcare AI would normally carry. The residual risks are clinical (giving advice it should not)
and informational (stating something untrue), and both are mitigated in code rather than by
prompt instruction alone.

**Overall residual risk: LOW–MODERATE**, acceptable for a supervised pilot.

---

## Risk Register

Likelihood and impact are rated for the **prototype as built**.

| # | Risk | Likelihood | Impact | Mitigation | Residual |
|---|---|---|---|---|---|
| R1 | AI gives medical advice or diagnoses | Low | **Critical** | Tier-2 triage in code; system prompt prohibition; all clinical questions routed to care team; verified by scenario tests | Low |
| R2 | Emergency mishandled or slow-routed | Low | **Critical** | Tier-1 triage runs before retrieval; **model bypassed entirely**; fixed 911/988 response; 17/17 triage tests pass, and 10/10 ordinary questions are not over-escalated | Low |
| R3 | Hallucinated fact (wrong room, phone, policy, price) | Low–Moderate | High | Strict grounding to retrieved context; relevance gate; explicit refusal script; citations on every answer; 0/6 hallucinations on out-of-scope tests | Low |
| R4 | PHI exposure | **Very low** | Critical | No EHR access by design; identifiers redacted before processing; never echoed; patient warned | Very low |
| R5 | Patient believes they are talking to a human | Very low | Moderate | Persistent header disclosure; system prompt mandate; disclaimer under every input | Very low |
| R6 | Over-escalation trains patients to ignore warnings | Moderate | Moderate | Tier-1 exclusions so "where is the ED?" is wayfinding, not crisis; tested explicitly | Low |
| R7 | Stale knowledge base (old hours, changed policy) | Moderate | Moderate | Review dates in frontmatter, displayed with every citation; named owning department; version control | Moderate |
| R8 | Retrieval misses a paraphrase and the answer is unhelpful | Moderate | Low | Synonym expansion; heading-coverage scoring; diversity caps; honest "I don't have that" fallback | Low–Moderate |
| R9 | Inequitable service across patient populations | Low | High | Plain language; surfaces free interpretation and disability accommodations; non-AI path always available | Low |
| R10 | Prompt injection via user input | Low | Moderate | Context marked as reference not instructions; deterministic guardrails run before the model and cannot be talked out of | Low |
| R11 | Vendor/API outage mid-demo or in service | Moderate | Low | Retry with backoff; graceful degradation shows source passages verbatim rather than an error | Low |
| R12 | Over-reliance reduces appropriate clinical contact | Low | Moderate | Every clinical topic ends with a route to the care team; scope limited to navigation | Low |

---

## Regulatory Compliance

### HIPAA Privacy Rule

| Requirement | Status |
|---|---|
| Minimum necessary | **Exceeds** — no PHI is accessed at all |
| Permitted uses and disclosures | N/A — no PHI processed |
| Patient right of access | Unaffected; assistant directs patients to Health Information Management |
| Disclosure to family members | Assistant states that an adult's records require written authorization and does not attempt to mediate |
| Notice of privacy practices | Reflected in the hospital policies knowledge source |

### HIPAA Security Rule

| Safeguard | Prototype | Production requirement |
|---|---|---|
| Access control | Runs locally; no patient data stored | Portal-authenticated session; RBAC |
| Audit controls | Every answer records triage verdict, retrieved passages, scores, latency, and whether the model ran | Centralized, retained audit log |
| Transmission security | HTTPS to the model provider | TLS throughout; private endpoints |
| Integrity | Knowledge base under version control | Signed content pipeline |
| Business Associate Agreement | **Not in place — prototype only** | **Required before any PHI-adjacent use.** Groq is not covered by a CareConnect BAA; production would use Azure OpenAI or another BAA-covered service under CareConnect's existing Microsoft agreement |

> **Explicit limitation.** The prototype sends patient *questions* to a third-party model provider
> without a BAA. This is acceptable only because no PHI is involved and the knowledge base is
> synthetic. It is **not** acceptable for production, and it is the first thing to change.

### Charter Constraints

| Constraint | Implementation | Verified |
|---|---|---|
| Never diagnose illnesses | Tier-2 triage + prompt prohibition | ✔ scenario test |
| Never replace licensed professionals | All clinical topics route to care team | ✔ scenario test |
| Clearly identify as an AI assistant | Persistent header + prompt mandate | ✔ visible in UI |
| Encourage emergency services for emergencies | Tier-1, model bypassed | ✔ 4 triage tests |
| Escalate clinical questions | Tier-2 with routing banner | ✔ scenario test |
| Protect patient confidentiality | No EHR access; PHI redaction | ✔ scenario test |
| Evidence-based educational information only | Grounded retrieval + citations | ✔ scenario test |

### Other Applicable Requirements

- **Section 1557 / non-discrimination** — plain language, interpretation surfaced at no cost,
  accessible interface (keyboard navigable, responsive, honours reduced-motion).
- **No Surprises Act** — the assistant explains the right to a Good Faith Estimate rather than
  quoting prices.
- **ONC information blocking** — the assistant explains why results appear before a clinician
  calls, instead of concealing them.
- **FDA** — CareGuide AI is **not** a medical device. It performs no diagnosis, triage, or
  clinical decision support. Maintaining that boundary is what keeps it out of device regulation,
  which is a further reason the Tier-1/Tier-2 guardrails are enforced in code.

---

## Responsible AI Checklist (Workbook §9)

| Item | Status | Evidence |
|---|---|---|
| Privacy protected | ✔ | No EHR access; redaction verified by test |
| Explainable recommendations | ✔ | Citations on every answer; retrieval panel shows passages and scores |
| Human oversight included | ✔ | Three-tier escalation; emergencies never reach the model |
| Fair and unbiased | ✔ | Same grounded source for every patient; low temperature for consistency |
| Secure handling of data | ⚠ | Adequate for prototype; BAA and private hosting required for production |
| Accessibility considered | ✔ | Plain language, keyboard access, responsive, reduced-motion, accommodations surfaced |
| Limitations communicated | ✔ | Persistent disclosure; explicit refusals; limitations documented in README |

---

## Known Limitations

Stated plainly, because the Board should not learn them from a patient complaint:

1. **Synthetic knowledge base.** Content is realistic but written for this prototype. Phone
   numbers and room numbers are invented.
2. **No system integration.** Cannot look up a real appointment, result, or balance.
3. **No BAA with the model provider.** Prototype only.
4. **English only.** The assistant surfaces interpretation services but does not itself translate.
5. **Lexical retrieval.** Can miss a paraphrase sharing no vocabulary with the source; synonym
   expansion covers common cases.
6. **No authentication.** Anyone with the URL can use it. Production sits inside the authenticated
   portal session.
7. **Free-tier quota.** Free-tier keys carry a daily token cap, metered per model. This is a
   prototype-hosting constraint, not a product limit, and disappears with the paid/BAA hosting
   required for pilot anyway.
8. **No conversation memory.** Each question is answered independently; follow-ups that rely on
   the previous turn will not resolve.

---

## Recommended Controls Before Pilot

| Priority | Control |
|---|---|
| **1** | Execute a BAA and move inference to Azure OpenAI under the existing Microsoft agreement |
| **2** | Clinical review and sign-off of the knowledge base by the owning departments |
| **3** | Independent red-team of the guardrails, including adversarial and non-English phrasing |
| **4** | Centralized audit logging with retention aligned to CareConnect policy |
| **5** | Approval by the AI Governance Committee, including patient representatives |
| **6** | Limited pilot (one service line), with escalation rate and satisfaction monitored weekly |
| **7** | Documented rollback: a single switch reverts to the existing portal FAQ |

## Monitoring in Pilot

| Signal | Why it matters | Action threshold |
|---|---|---|
| Escalation rate | Too low suggests missed clinical questions; too high suggests over-triage | Investigate outside 5–15% |
| "I don't have that" rate | Measures knowledge gaps | >20% → content backlog |
| Patient satisfaction on AI turns | Direct KPI | Below baseline → pause |
| Emergency triggers | Confirms Tier 1 fires in the real world | Any missed case → immediate review |
| Answers without citations | Should be zero for grounded answers | Any occurrence → investigate |
