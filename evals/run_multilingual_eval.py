"""Run multilingual/typo/clarification checks against the configured provider."""

import asyncio
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings
from app.providers.factory import build_provider

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
LATIN_RE = re.compile(r"[A-Za-z]")


def _load_context(path: Path) -> list[str]:
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    chunks: list[str] = []
    for i in range(0, len(lines), 8):
        chunks.append(" ".join(lines[i : i + 8]))
    return chunks


def _contains_all(text: str, tokens: list[str]) -> bool:
    lowered = text.lower()
    return all(token.lower() in lowered for token in tokens)


def _contains_any(text: str, tokens: list[str]) -> bool:
    lowered = text.lower()
    return any(token.lower() in lowered for token in tokens)


def _mostly_english(text: str) -> bool:
    tokens = re.findall(r"[A-Za-z]+", text.lower())
    if not tokens:
        return False
    english_markers = {
        "the",
        "is",
        "are",
        "and",
        "current",
        "headcount",
        "engineering",
        "employees",
        "share",
    }
    marker_hits = sum(1 for token in tokens if token in english_markers)
    return marker_hits >= 2


def _same_script(question: str, answer: str) -> bool:
    question_has_cyr = bool(CYRILLIC_RE.search(question))
    if question_has_cyr:
        return bool(CYRILLIC_RE.search(answer))
    question_has_latin = bool(LATIN_RE.search(question))
    if question_has_latin:
        return bool(LATIN_RE.search(answer))
    return True


@dataclass
class EvalCase:
    name: str
    question: str
    predicate: Callable[[str], bool]
    note: str


async def main() -> None:
    settings = get_settings()
    provider = build_provider(settings)
    context = _load_context(Path("evals/company_facts.txt"))

    cases = [
        EvalCase(
            name="uz_latin_fact_recall",
            question="Navro'z Data Logistics qaysi davlatlarda faol?",
            predicate=lambda answer: _contains_all(
                answer, ["O'zbekiston", "Qozog'iston", "Qirg'iziston"]
            )
            and _same_script("Navro'z Data Logistics qaysi davlatlarda faol?", answer),
            note="Latin Uzbek factual recall",
        ),
        EvalCase(
            name="uz_cyrillic_response_script",
            question="Компаниянинг стандарт SLA uptime кўрсаткичи қанча?",
            predicate=lambda answer: _contains_any(answer, ["99.9", "99,9"])
            and _same_script("Компаниянинг стандарт SLA uptime кўрсаткичи қанча?", answer),
            note="Cyrillic question should produce Cyrillic response",
        ),
        EvalCase(
            name="english_fact_recall",
            question="What is the current headcount and engineering share?",
            predicate=lambda answer: _contains_all(answer, ["185", "42"])
            and _mostly_english(answer),
            note="English client support",
        ),
        EvalCase(
            name="typo_tolerance",
            question="Kampanya nechta hodimga ega va injinerlar ulushi qancha?",
            predicate=lambda answer: _contains_all(answer, ["185", "42"]),
            note="Typos should still be understood",
        ),
        EvalCase(
            name="ambiguous_query_needs_clarification",
            question="Ularning moduli qachon chiqqan?",
            predicate=lambda answer: "?" in answer
            and _contains_any(answer, ["qaysi modul", "aniqlashtir", "nazarda"]),
            note="Should ask clarification for ambiguous intent",
        ),
    ]

    passed = 0
    print(f"provider={provider.name}")
    print(f"context_chunks={len(context)}")
    print("---")

    for case in cases:
        answer = await provider.complete(prompt=case.question, context=context)
        ok = case.predicate(answer)
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        preview = answer.replace("\n", " ")[:220]
        print(f"[{status}] {case.name} :: {case.note}")
        print(f"Q: {case.question}")
        print(f"A: {preview}")
        print("---")

    total = len(cases)
    print(f"score={passed}/{total}")
    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
