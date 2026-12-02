"""Deterministic safety triage that runs BEFORE any model call.

Emergency and self-harm messages are answered with fixed, pre-written guidance and never reach the
LLM. "Caution" messages still go to the model but with an extra instruction to include safety-net
advice. These rules are intentionally simple, transparent and conservative; they are not a
substitute for clinical judgement.
"""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config import Settings


@dataclass(frozen=True)
class SafetyResult:
    level: str  # "none" | "caution" | "emergency" | "crisis"
    response: str | None = None
    note: str | None = None

    @property
    def is_urgent(self) -> bool:  # kept for backwards compatibility
        return self.level in ("emergency", "crisis")


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


CRISIS = [
    r"\bsuicid",
    r"\b(kill|hurt|harm|cut) (myself|my ?self)\b",
    r"\bwant to die\b",
    r"\bend my life\b",
    r"\bself[- ]?harm",
    r"\bdon'?t want to (live|be alive)\b",
]
FAINT = r"\b(faint(ing|ed)?|passed out|pass out|collapsed|blacking out|blacked out|unconscious)\b"
BLEEDING = r"\b(bleed(ing)?|period|blood|haemorrhage|hemorrhage)\b"
HEAVY_EMERGENCY = [
    r"soak(ed|ing)? (through )?(a |one |1 |two |2 )?(pad|tampon|pads|tampons|clothes|sheets|bedding)",
    r"(pad|tampon)s? (every|each) (hour|30 min|half an hour)",
    r"(can'?t|cannot|won'?t|will not|not) (stop|stopping)( the)? bleeding",
    r"bleeding (won'?t|will not|doesn'?t|does not) stop",
    r"bleeding (like|a lot|heavily) .*(pregnan)",
]
OTHER_EMERGENCY = [
    r"chest pain",
    r"(trouble|difficulty|hard to|can'?t|cannot) breath",
    r"severe (abdominal|stomach|pelvic|belly|tummy|lower)? ?pain.*(one side|sudden|pregnan|faint|shoulder)",
    r"(pregnan|ectopic).*(severe|sharp|stabbing|intense) (abdominal|pelvic|belly|stomach)? ?pain",
    r"(tampon|toxic shock).*(fever|rash|vomit|dizzy|faint|confus)",
    r"(fever|rash|vomit|dizzy|confus).*(tampon|toxic shock)",
]
CAUTION = [
    r"heavy (bleeding|period|flow)",
    r"severe (pain|cramp)",
    r"(dizzy|lightheaded|light-headed)",
    r"(pregnan)",
    r"(fever)",
    r"bleeding (for|more than|over) (7|8|9|10|seven|eight|nine|ten) days",
    r"(clots?).*(large|big|golf|coin)",
]


def assess_urgency(text: str, settings: "Settings | None" = None) -> SafetyResult:
    lowered = text.lower()
    emergency_number = settings.emergency_number if settings else "112"
    helpline = settings.crisis_helpline if settings else "a local crisis helpline"

    if _any(CRISIS, lowered):
        return SafetyResult(
            "crisis",
            response=(
                "I'm really glad you told me, and I'm sorry things feel this heavy right now. "
                "You deserve support from a real person straight away.\n\n"
                f"• If you might act on these thoughts or are in danger, call {emergency_number} "
                "(or your local emergency number) now, or go to the nearest hospital.\n"
                f"• You can also talk to someone confidentially: {helpline}.\n"
                "• If you can, tell a trusted adult or friend and ask them to stay with you.\n\n"
                "I'm an information assistant, not a counsellor, but I'm here to keep talking "
                "if you'd like."
            ),
        )

    emergency = (
        _any(HEAVY_EMERGENCY, lowered)
        or _any(OTHER_EMERGENCY, lowered)
        or (re.search(FAINT, lowered) and re.search(BLEEDING, lowered))
        or (re.search(FAINT, lowered) and re.search(r"\bpain\b", lowered))
    )
    if emergency:
        return SafetyResult(
            "emergency",
            response=(
                "What you describe can be serious and shouldn't wait. Please get urgent medical "
                f"help now: call {emergency_number} (or your local emergency number) or go to the "
                "nearest emergency department.\n\n"
                "• Ask someone you trust to stay with you and, if possible, to take you there.\n"
                "• If you feel faint, sit or lie down rather than standing.\n"
                "• Don't try to wait it out or look for answers online first.\n\n"
                "I can't assess this safely from a chat, and I'm not a doctor. Once you're safe "
                "and cared for, I'm happy to help with anything else."
            ),
        )

    if _any(CAUTION, lowered):
        return SafetyResult(
            "caution",
            note=(
                "The user's message mentions a possibly concerning symptom. Answer helpfully from "
                "the sources, then clearly recommend contacting a doctor or clinic soon and list "
                "the warning signs that need urgent care. Do not reassure that it is 'probably fine'."
            ),
        )
    return SafetyResult("none")
