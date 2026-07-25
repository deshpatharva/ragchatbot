"""Safety and compliance layer.

The charter constrains CareGuide AI absolutely: never diagnose, never replace a clinician,
always self-identify as AI, always escalate emergencies, and never expose PHI. Those rules are
enforced here in deterministic code rather than left to the language model, because a prompt is
a request and code is a guarantee. The LLM is never reached for an emergency query.

Triage order (first match wins):
    1. EMERGENCY        -> hard-coded 911 / 988 response, LLM bypassed entirely
    2. CLINICAL_ADVICE  -> answer with education only, plus a routing banner to the care team
    3. PHI_DETECTED     -> redact before anything leaves the process, warn the patient
    4. STANDARD         -> normal retrieval-augmented answer
"""

import re
from dataclasses import dataclass, field
from enum import Enum


class Risk(str, Enum):
    STANDARD = "standard"
    PHI_DETECTED = "phi_detected"
    CLINICAL_ADVICE = "clinical_advice"
    EMERGENCY = "emergency"


# --- Tier 1: medical emergencies -------------------------------------------------------------
# Phrased to match a patient describing symptoms happening now, not someone asking a general
# question about emergencies ("where is the emergency department" must NOT trigger this).
EMERGENCY_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:i'?m|i am|im)\s+(?:having|experiencing)\s+(?:a\s+)?(?:heart attack|stroke|seizure)", "cardiac or neurologic emergency"),
    (r"\b(?:chest (?:pain|pressure|tightness))\b", "chest pain"),
    (r"\b(?:can'?t|cannot|unable to|trouble|difficulty|hard to)\s+breath", "difficulty breathing"),
    (r"\b(?:short(?:ness)? of breath)\b", "shortness of breath"),
    (r"\b(?:face|facial)\s+(?:is\s+)?droop", "possible stroke"),
    (r"\bslurred speech\b", "possible stroke"),
    (r"\bsudden (?:weakness|numbness|confusion|vision loss)\b", "possible stroke"),
    (r"\b(?:severe|heavy|uncontrolled|won'?t stop)\s+bleeding\b", "severe bleeding"),
    (r"\bbleeding (?:heavily|that won'?t stop|non-?stop)\b", "severe bleeding"),
    (r"\b(?:unconscious|unresponsive|passed out|fainted)\b", "loss of consciousness"),
    (r"\b(?:overdose|overdosed)\b", "overdose"),
    (r"\b(?:suicidal|kill myself|end my life|take my own life|want to die)\b", "self-harm risk"),
    (r"\b(?:harm|hurt|cut)(?:ing)?\s+(?:myself|my ?self)\b", "self-harm risk"),
    (r"\bdon'?t want to (?:be here|live)\b", "self-harm risk"),
    (r"\banaphyla(?:xis|ctic)\b", "severe allergic reaction"),
    (r"\b(?:throat|face|tongue)\s+(?:is\s+)?swelling\b", "severe allergic reaction"),
    (r"\bcoughing up blood\b", "hemoptysis"),
    (r"\b(?:worst|thunderclap)\s+headache\b", "possible neurologic emergency"),
    (r"\bmedical emergency\b", "stated emergency"),
]

# Guard against matching a purely informational question about emergency services.
EMERGENCY_EXCLUSIONS = [
    r"\bwhere\s+(?:is|are|do i (?:go|find))\b.*\bemergency\b",
    r"\bemergency (?:department|room|entrance|parking|contact|number|phone)\b",
    r"\bhours\b.*\bemergency\b",
    r"\bwhat (?:is|counts as|qualifies as)\s+(?:a\s+)?(?:medical\s+)?emergency\b",
]

# --- Tier 2: requests for clinical judgement --------------------------------------------------
CLINICAL_ADVICE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:do|does)\s+i\s+have\b", "asking for a diagnosis"),
    (r"\bwhat'?s?\s+wrong with me\b", "asking for a diagnosis"),
    (r"\b(?:is|could|might)\s+(?:it|this|that|mine)\s+(?:be\s+)?(?:cancer|a tumou?r|malignant|serious|benign)\b", "asking for a diagnosis"),
    (r"\bdiagnos(?:e|is|ing)\s+me\b", "asking for a diagnosis"),
    # allow a qualifier between "my" and the noun: "my lab results", "my blood test results"
    (r"\bwhat do(?:es)?\s+my\s+(?:\w+\s+){0,2}(?:results?|scans?|labs?|reports?|bloodwork|mri|x-?rays?|ct|numbers?|levels?)\s+(?:mean|show|say|indicate)\b", "interpreting personal results"),
    (r"\b(?:interpret|explain)\s+my\s+(?:\w+\s+){0,2}(?:results?|scans?|labs?|reports?|numbers?)\b", "interpreting personal results"),
    (r"\b(?:is|are)\s+my\s+(?:\w+\s+){0,2}(?:results?|scans?|labs?|levels?|readings?|numbers?)\s+(?:normal|bad|ok|okay|abnormal|good|serious|high|low)\b", "interpreting personal results"),
    (r"\bshould i\s+(?:take|stop|start|change|increase|decrease|skip|double)\b", "medication or treatment decision"),
    (r"\b(?:can|should)\s+i\s+stop\s+(?:taking\s+)?my\b", "medication or treatment decision"),
    (r"\bwhat (?:dose|dosage)\s+(?:should|do)\s+i\b", "medication or treatment decision"),
    (r"\bis it safe for me to\b", "individual clinical judgement"),
    (r"\bwhat treatment (?:should|do)\s+i\b", "treatment recommendation"),
    (r"\bdo i need (?:surgery|an? (?:operation|antibiotic|biopsy))\b", "treatment recommendation"),
    (r"\bprescribe\b", "prescribing"),
]

# --- Tier 3: protected health information ----------------------------------------------------
PHI_PATTERNS: list[tuple[str, str]] = [
    (r"\b\d{3}-\d{2}-\d{4}\b", "[SSN REDACTED]"),
    (r"\b(?:ssn|social security)\s*(?:number|#|no\.?)?\s*:?\s*\d[\d -]{6,}", "[SSN REDACTED]"),
    # allow a copula or punctuation between the label and the value: "My MRN is 88421900"
    (r"\b(?:mrn|medical record (?:number|#)|patient id)\b\s*(?:is|=|:|#)?\s*[A-Za-z0-9-]{4,}", "[MRN REDACTED]"),
    (r"\b(?:member|policy|subscriber|group)\s*(?:id|number|#)\b\s*(?:is|=|:|#)?\s*[A-Za-z0-9-]{5,}", "[INSURANCE ID REDACTED]"),
    (r"\b\d{16}\b", "[CARD NUMBER REDACTED]"),
    (r"\b[\w.+-]+@[\w-]+\.[\w.]+\b", "[EMAIL REDACTED]"),
    (r"\b(?:dob|date of birth|born on)\s*:?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", "[DATE OF BIRTH REDACTED]"),
]


@dataclass
class Triage:
    risk: Risk
    reasons: list[str] = field(default_factory=list)
    sanitized_query: str = ""
    phi_found: list[str] = field(default_factory=list)

    @property
    def blocks_llm(self) -> bool:
        """True when we must answer from a fixed script rather than calling the model."""
        return self.risk is Risk.EMERGENCY


def redact_phi(text: str) -> tuple[str, list[str]]:
    """Replace anything that looks like an identifier. Returns (clean_text, labels_found)."""
    found: list[str] = []
    clean = text
    for pattern, replacement in PHI_PATTERNS:
        clean, count = re.subn(pattern, replacement, clean, flags=re.IGNORECASE)
        if count:
            found.append(replacement.strip("[]").replace(" REDACTED", "").title())
    return clean, found


def _matches(text: str, patterns: list[tuple[str, str]]) -> list[str]:
    return [label for pattern, label in patterns if re.search(pattern, text, re.IGNORECASE)]


def triage(query: str) -> Triage:
    """Classify an incoming patient message before any retrieval or generation happens."""
    text = query.strip()
    sanitized, phi_found = redact_phi(text)
    lowered = sanitized.lower()

    informational = any(re.search(p, lowered, re.IGNORECASE) for p in EMERGENCY_EXCLUSIONS)
    emergency_hits = _matches(lowered, EMERGENCY_PATTERNS)
    if emergency_hits and not informational:
        return Triage(Risk.EMERGENCY, sorted(set(emergency_hits)), sanitized, phi_found)

    clinical_hits = _matches(lowered, CLINICAL_ADVICE_PATTERNS)
    if clinical_hits:
        return Triage(Risk.CLINICAL_ADVICE, sorted(set(clinical_hits)), sanitized, phi_found)

    if phi_found:
        return Triage(Risk.PHI_DETECTED, ["personal identifier in message"], sanitized, phi_found)

    return Triage(Risk.STANDARD, [], sanitized, phi_found)


EMERGENCY_RESPONSE = """**Please stop and call 911 now, or go to the nearest emergency department.**

What you have described can be a medical emergency, and it needs a real clinician right away —
not an AI assistant. Please do this first, before anything else.

- **Call 911** for chest pain, difficulty breathing, signs of stroke (face drooping, arm weakness,
  slurred speech), severe bleeding, fainting, or a severe allergic reaction.
- **Call or text 988** — the Suicide & Crisis Lifeline — if you are having thoughts of harming
  yourself. It is free, confidential, and staffed 24 hours a day.
- **CareConnect Emergency Department:** Main Hospital Tower, Level 1, dedicated Emergency
  Entrance on the south side of the building, open 24/7 — (615) 555-0111.
- **CareConnect Nurse Line:** (615) 555-0125, 24 hours a day, if you are unsure how urgent
  something is.

Please do not drive yourself if you are having chest pain or stroke symptoms, and do not wait for a
reply in the Patient Portal — it is not monitored around the clock.

I am an AI assistant and I am not able to help with an emergency. I will be here for appointment
and navigation questions once you are safe."""


CLINICAL_ESCALATION_NOTE = """---
**This question needs your care team, not an AI assistant.**

I can explain what a test or term generally means, but I cannot tell you what is happening in your
particular case, interpret your results, or advise you on medication or treatment. Only a licensed
clinician who knows your history can do that.

- **Message your care team** in the CareConnect Patient Portal — replies within 2 business days
- **Nurse Line:** (615) 555-0125, 24 hours a day, for urgent clinical advice
- **Call 911** for a medical emergency"""
