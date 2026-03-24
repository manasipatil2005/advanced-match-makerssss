from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

ALLOWED_DOMAINS = {"finance", "personality", "family", "lifestyle", "dealbreakers"}
DOMAIN_PRIORITY = ["dealbreakers", "finance", "family", "lifestyle", "personality"]

DOMAIN_RULES: Dict[str, List[Tuple[str, int, bool]]] = {
    
    "finance": [
        ("income", 3, False),
        ("salary", 3, False),
        ("expenses", 3, False),
        ("budget", 3, False),
        ("savings", 3, False),
        ("loan", 3, False),
        ("debt", 3, False),
        ("investment", 3, False),
        ("emi", 4, False),
        ("credit card", 4, True),
        ("mutual fund", 4, True),
    ],
    "personality": [
        ("introvert", 3, False),
        ("extrovert", 3, False),
        ("temperament", 3, False),
        ("values", 2, False),
        ("communication", 3, False),
        ("conflict", 2, False),
        ("empathy", 3, False),
        ("anger", 3, False),
        ("behavior", 2, False),
    ],
    "family": [
        ("family", 3, False),
        ("parents", 4, False),
        ("siblings", 3, False),
        ("relatives", 2, False),
        ("responsibilities", 2, False),
        ("family background", 4, True),
        ("family expectations", 4, True),
    ],
    "lifestyle": [
        ("hobbies", 3, False),
        ("travel", 3, False),
        ("diet", 3, False),
        ("routine", 3, False),
        ("fitness", 3, False),
        ("gym", 2, False),
        ("food", 2, False),
        ("sleep", 2, False),
        ("smoking", 3, False),
        ("drinking", 3, False),
    ],
    "dealbreakers": [
        ("dealbreaker", 5, False),
        ("non negotiable", 5, True),
        ("non-negotiable", 5, False),
        ("must have", 4, True),
        ("must not", 4, True),
        ("cannot", 3, False),
        ("never", 3, False),
        ("strict", 3, False),
        ("red flag", 4, True),
    ],
}

def _normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text

def _word_match(text: str, word: str) -> bool:
    
    return re.search(rf"\b{re.escape(word)}\b", text) is not None

def _match(text: str, term: str, is_phrase: bool) -> bool:
    return (term in text) if is_phrase else _word_match(text, term)

def _score(text: str) -> Dict[str, int]:
    text = _normalize(text)
    scores = {d: 0 for d in ALLOWED_DOMAINS}

    for domain, rules in DOMAIN_RULES.items():
        for term, weight, is_phrase in rules:
            if _match(text, term, is_phrase):
                scores[domain] += weight

    return scores

def choose_domain(
    text: str,
    active_domain: Optional[str] = None,
    default: str = "finance",
    min_score: int = 2,   
) -> Optional[str]:
    
    if active_domain in ALLOWED_DOMAINS:
        return active_domain

    scores = _score(text)
    best_domain = max(scores, key=scores.get)
    best_score = scores[best_domain]

    
    if best_score < min_score:
        return default

    
    top = [d for d, s in scores.items() if s == best_score]
    if len(top) > 1:
        for d in DOMAIN_PRIORITY:
            if d in top:
                return d

    return best_domain
