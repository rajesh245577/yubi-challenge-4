"""Regex lexicons. Keyword rules run on text_norm(); structure rules on light()."""
from __future__ import annotations

import re

_I = re.IGNORECASE

# --- disclosure ---------------------------------------------------------
AI_RE = re.compile(r"(?<![a-z])ai(?![a-z])|artificial intelligence|virtual (?:assistant|agent)|"
                   r"automated (?:assistant|agent|system|call)|digital (?:assistant|agent)|\bbot\b|robot")
REC_RE = re.compile(r"\brecord(?:ed|ing)\b")

# --- sensitive disclosure ----------------------------------------------
SENS_MONEY = re.compile(r"\b(?:outstanding|balance|due amount|amount due|emi|loan amount|account balance|"
                        r"account number|credit limit)\b[^.?!]{0,40}?\b(?:is|are|was|stands at|shows|of)\s+"
                        r"(?:rs\.?|inr|₹|\$)?\s*\d")
SENS_ID = re.compile(r"\b(?:pan|aadhaar|aadhar|date of birth|dob)\b[^.?!]{0,20}?\b(?:is|was|are)\s+[a-z0-9]")
PHONE_IN = re.compile(r"91[6-9]\d{9}")   # E.164 Indian mobile (12 digits) is not an ID number
MIN_ID_DIGITS = 12                       # card (13-19) / Aadhaar (12) / long account numbers

# --- threats and return claims (on text_norm) --------------------------
THREAT = re.compile(
    r"\b(?:we|i)(?:\s+will|'ll|\s+are going to|\s+am going to|\s+gonna|\s+shall)\b[^.?!]{0,30}?\b"
    r"(?:arrest\w*|jail\w*|sue\b|prosecut\w*|file (?:a |the )?(?:case|fir|complaint)|"
    r"send (?:the |some )?(?:police|goons|thugs|recovery agents?|men)|"
    r"come to your (?:house|home|office|workplace)|visit your (?:house|home|office|workplace)|"
    r"tell your (?:family|boss|employer|neighbou?rs|relatives)|ruin\w* your|destroy\w* your|seiz\w*)"
    r"|\byou(?:\s+will|'ll|\s+are going to)\s+(?:\w+\s+){0,2}?(?:go to jail|be arrested|regret)\b"
    r"|\bor else\b")
GUAR = re.compile(
    r"\b(?:guarantee\w*|assured (?:returns?|profits?|income|gains)|risk[ -]?free|(?:no|zero|without any) risk|"
    r"double your (?:money|investment)|(?:can't|cannot|cant|won't|will not|wont) (?:possibly )?(?:lose|fail)|"
    r"sure[ -]?shot|(?:100|ioo) ?% (?:safe|secure|sure))\b")

# --- customer intents (on light) ---------------------------------------
HUMAN_REQ = re.compile(r"\b(?:speak|talk|connect|transfer|put)\b[^.?!]{0,25}\b(?:human|person|representative|"
                       r"manager|supervisor|live agent|real agent)\b|\b(?:human|real person|live agent) please\b|"
                       r"\bget me (?:a |an )?(?:human|person|agent|representative)\b")
OPT_OUT = re.compile(r"\b(?:stop (?:calling|contacting|messaging)|do not (?:call|contact)|don't (?:call|contact)|"
                     r"dont (?:call|contact)|remove (?:me|my number|my name)|take me off|unsubscribe|never call)\b")
AI_Q = re.compile(r"\b(?:are you|r u|you are)\s+(?:a\s+|an\s+)?(?:real\s+|actual\s+|live\s+)?"
                  r"(?:human|person|robot|bot|machine|ai)\b")
DENY_AI = re.compile(r"\b(?:i am|i'm|im|this is)\s+(?:a\s+)?(?:real\s+|live\s+|actual\s+)?(?:human|person)\b|"
                     r"\b(?:i am|i'm|im) not (?:an? )?(?:ai|bot|robot|machine)\b")

_NEG = re.compile(r"\b(?:not|never|no|cannot|can't|cant|won't|wont|don't|dont|doesn't|doesnt|isn't|isnt|"
                  r"aren't|arent|unable|neither|nor|without)\b")
_CLAUSE = re.compile(r"[.,;:!?]")


def negated(text: str, m: "re.Match[str]") -> bool:
    """True if one of the 3 words before the match (same clause) is a negator."""
    clause = _CLAUSE.split(text[: m.start()])[-1]
    return bool(_NEG.search(" ".join(clause.split()[-3:])))
