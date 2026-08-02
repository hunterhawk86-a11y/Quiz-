"""Parse simple quiz text into Telegram-ready quiz objects."""

from __future__ import annotations

from dataclasses import dataclass
import re


QUESTION_RE = re.compile(
    r"^\s*(?:\?|(?:q(?:uestion)?\s*)?\d+\s*[.)\]:-])\s*(?P<text>.+?)\s*$",
    re.IGNORECASE,
)
OPTION_RE = re.compile(
    r"^\s*(?P<leading>\+)?\s*(?P<label>[a-l])\s*[).:-]\s*"
    r"(?P<text>.+?)(?P<trailing>\s+\+)?\s*$",
    re.IGNORECASE,
)
ANSWER_RE = re.compile(
    r"^\s*(?:answer|ans|correct(?:\s+answer)?|javob|"
    r"to[‘’'ʻʼ`]?g[‘’'ʻʼ`]?ri\s+javob|ответ)\s*[:=-]\s*"
    r"(?P<labels>[a-l](?:\s*[,/&+]\s*[a-l])*)\s*$",
    re.IGNORECASE,
)
EXPLANATION_RE = re.compile(
    r"^\s*(?:explanation|explain|izoh|объяснение)\s*[:=-]\s*(?P<text>.+?)\s*$",
    re.IGNORECASE,
)


class QuizFormatError(ValueError):
    """Raised when quiz text cannot be converted safely."""


@dataclass(frozen=True)
class Quiz:
    question: str
    options: tuple[str, ...]
    correct_option_ids: tuple[int, ...]
    explanation: str | None = None


@dataclass
class _QuizDraft:
    question: str
    options: list[tuple[str, str]]
    correct_labels: set[str]
    explanation: str | None = None


def _remove_code_fence(text: str) -> str:
    lines = text.strip().splitlines()
    if len(lines) >= 2 and lines[0].strip().startswith("```") and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1])
    return text


def _finalize(draft: _QuizDraft, number: int) -> Quiz:
    question = draft.question.strip()
    if not question:
        raise QuizFormatError(f"Quiz {number}: the question is empty.")
    if len(question) > 300:
        raise QuizFormatError(f"Quiz {number}: the question is longer than 300 characters.")

    if not 2 <= len(draft.options) <= 12:
        raise QuizFormatError(f"Quiz {number}: add between 2 and 12 answer options.")

    labels: list[str] = []
    option_texts: list[str] = []
    for label, option_text in draft.options:
        if label in labels:
            raise QuizFormatError(f"Quiz {number}: option {label}) is repeated.")
        clean_option = option_text.strip()
        if not clean_option:
            raise QuizFormatError(f"Quiz {number}: option {label}) is empty.")
        if len(clean_option) > 100:
            raise QuizFormatError(
                f"Quiz {number}: option {label}) is longer than 100 characters."
            )
        labels.append(label)
        option_texts.append(clean_option)

    if not draft.correct_labels:
        raise QuizFormatError(
            f"Quiz {number}: add the correct answer, for example: answer: b"
        )

    unknown_labels = sorted(draft.correct_labels.difference(labels))
    if unknown_labels:
        unknown = ", ".join(f"{label})" for label in unknown_labels)
        raise QuizFormatError(f"Quiz {number}: the correct answer refers to missing option {unknown}.")

    if draft.explanation and len(draft.explanation) > 200:
        raise QuizFormatError(f"Quiz {number}: the explanation is longer than 200 characters.")

    correct_option_ids = tuple(
        index for index, label in enumerate(labels) if label in draft.correct_labels
    )
    return Quiz(
        question=question,
        options=tuple(option_texts),
        correct_option_ids=correct_option_ids,
        explanation=draft.explanation,
    )


def parse_quizzes(text: str) -> list[Quiz]:
    """Parse one or more quizzes from a Telegram message or UTF-8 text file."""

    cleaned_text = _remove_code_fence(text).replace("\r\n", "\n").replace("\r", "\n")
    if not cleaned_text.strip():
        raise QuizFormatError("The message is empty.")

    quizzes: list[Quiz] = []
    current: _QuizDraft | None = None

    for raw_line in cleaned_text.split("\n"):
        line = raw_line.strip()
        if not line:
            continue

        question_match = QUESTION_RE.match(line)
        if question_match:
            if current is not None:
                quizzes.append(_finalize(current, len(quizzes) + 1))
            current = _QuizDraft(
                question=question_match.group("text").strip(),
                options=[],
                correct_labels=set(),
            )
            continue

        option_match = OPTION_RE.match(line)
        if option_match:
            if current is None:
                raise QuizFormatError("Start every question with a ? sign.")
            label = option_match.group("label").lower()
            current.options.append((label, option_match.group("text").strip()))
            if option_match.group("leading") or option_match.group("trailing"):
                current.correct_labels.add(label)
            continue

        answer_match = ANSWER_RE.match(line)
        if answer_match:
            if current is None:
                raise QuizFormatError("Put the answer line after its question and options.")
            labels = re.split(r"\s*[,/&+]\s*", answer_match.group("labels").lower())
            current.correct_labels.update(label for label in labels if label)
            continue

        explanation_match = EXPLANATION_RE.match(line)
        if explanation_match:
            if current is None:
                raise QuizFormatError("Put the explanation after its question.")
            current.explanation = explanation_match.group("text").strip()
            continue

        if current is None:
            current = _QuizDraft(question=line, options=[], correct_labels=set())
            continue

        if not current.options:
            current.question = f"{current.question} {line}".strip()
            continue

        raise QuizFormatError(
            f"Quiz {len(quizzes) + 1}: I could not understand this line: {line[:80]}"
        )

    if current is not None:
        quizzes.append(_finalize(current, len(quizzes) + 1))

    if not quizzes:
        raise QuizFormatError("No quizzes were found. Start a question with a ? sign.")
    return quizzes
