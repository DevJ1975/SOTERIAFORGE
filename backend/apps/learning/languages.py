"""Course languages: which ones Forge teaches in, and picking a learner's copy of a course.

A translated course is its own Course row (its own title, lessons, quiz and narration)
with `language` set and `translation_of` pointing at the English course. Together they
form a course family: one requirement in the training matrix, met by finishing any copy.

Locale codes are BCP 47. Mexican Spanish and Brazilian Portuguese are the regional forms
Jay chose; Arabic is Modern Standard Arabic, written right to left.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import Course

DEFAULT_LANGUAGE = "en"

LANGUAGES = {
    "en": "English",
    "es-MX": "Español (México)",
    "pt-BR": "Português (Brasil)",
    "ar": "العربية",
}
LANGUAGE_CHOICES = list(LANGUAGES.items())
RTL_LANGUAGES = frozenset({"ar"})


def normalize(language: str) -> str:
    """A supported locale code for `language` ("es", "es-mx" -> "es-MX"), else ""."""
    value = (language or "").strip().replace("_", "-")
    if not value:
        return ""
    for code in LANGUAGES:
        if code.lower() == value.lower():
            return code
    base = value.split("-")[0].lower()
    for code in LANGUAGES:
        if code.split("-")[0].lower() == base:
            return code
    return ""


def is_rtl(language: str) -> bool:
    return normalize(language) in RTL_LANGUAGES


def family_root(course: Course) -> Course:
    """The English (original) course a copy was translated from, or the course itself."""
    return course.translation_of if course.translation_of_id else course


def family_ids(course: Course) -> list:
    """Ids of the course and every translation of it (the same training requirement)."""
    from .models import Course

    root = family_root(course)
    return [root.pk, *Course.objects.filter(translation_of=root).values_list("pk", flat=True)]


def course_for_language(course: Course, language: str) -> Course:
    """The published copy of `course` in `language`, falling back to `course` itself."""
    from .models import Course, PublishStatus

    wanted = normalize(language)
    if not wanted or wanted == course.language:
        return course
    root = family_root(course)
    if root.language == wanted:
        return root if root.status == PublishStatus.PUBLISHED else course
    copy = (
        Course.objects.filter(translation_of=root, language=wanted, status=PublishStatus.PUBLISHED)
        .order_by("-updated_at")
        .first()
    )
    return copy or course
