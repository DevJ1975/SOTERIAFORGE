"""Check a translated lesson file against its English original.

A translation must keep the English file's shape exactly: the same keys, the same list
lengths, the same ids, answer flags, points, picture references and layout. Only display
text may change (titles, slide text, narration scripts, questions, options, feedback...).
This catches the mistakes a translator or an AI draft makes that would break grading or
the loader: a dropped option, a renamed id, a moved correct answer.

    python manage.py check_translation <lesson folder> --lang es-MX
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Keys whose string values are display text and are expected to change.
TEXT_KEYS = frozenset(
    {
        "title",
        "description",
        "summary",
        "text",
        "items",
        "label",
        "prompt",
        "correct",
        "incorrect",
        "alt",
        "imageAlt",
        "feedback",
        "finding",
        "objective",
        "objectives",
        "notes",
        "removeLabel",
        "proceedLabel",
        "why",
        "briefing",
        "body",
        "script",
        "cite",
        "intro",
    }
)
# Keys whose whole value belongs to the translation: the narration voice and the native
# reviewer's sign-off record.
FREE_KEYS = frozenset({"voice", "review", "status"})
# Text that may legitimately stay the same in every language (acronyms, standard numbers).
_UNCHANGED_OK = re.compile(r"^[\W\d_]*$|^[A-Z0-9 .\-/()§]+$")


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    untranslated: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def compare(english, local, path: str = "$", key: str | None = None, report=None) -> Report:
    report = report if report is not None else Report()
    if key in FREE_KEYS:
        return report
    if isinstance(english, dict):
        if not isinstance(local, dict):
            report.errors.append(f"{path}: expected an object")
            return report
        for k in english.keys() - local.keys():
            if k not in FREE_KEYS:
                report.errors.append(f"{path}.{k}: missing")
        for k in local.keys() - english.keys():
            report.errors.append(f"{path}.{k}: not in the English file")
        for k in english.keys() & local.keys():
            compare(english[k], local[k], f"{path}.{k}", k, report)
    elif isinstance(english, list):
        if not isinstance(local, list) or len(local) != len(english):
            report.errors.append(
                f"{path}: expected a list of {len(english)}, "
                f"got {len(local) if isinstance(local, list) else type(local).__name__}"
            )
            return report
        for i, (e, t) in enumerate(zip(english, local, strict=True)):
            compare(e, t, f"{path}[{i}]", key, report)
    elif isinstance(english, str) and key in TEXT_KEYS:
        if not isinstance(local, str) or not local.strip():
            if english.strip():
                report.errors.append(f"{path}: empty")
        elif local == english and not _UNCHANGED_OK.match(english) and len(english) > 3:
            report.untranslated.append(path)
    elif local != english:
        report.errors.append(f"{path}: must stay {english!r}, got {local!r}")
    return report
