"""Server-authoritative quiz grading: `forge_deck.grade_quiz`, the Rust crate in
`rust/forge-deck` (src/quiz.rs).

The apps can run the same grader as WebAssembly, so a preview, an offline attempt and
the server can't disagree. Only the server's result is stored (anti-cheat).

The Python rules below (`_is_correct_py`, `_grade_py`) are the fallback for an API image
whose `forge_deck` wheel predates `grade_quiz`. They run the same shared cases
(rust/forge-deck/tests/fixtures/quiz-grading.json), and can go once the wheel with
`grade_quiz` is in the image.
"""

import hashlib
import json
import re
from dataclasses import asdict, dataclass

from rest_framework import serializers

try:
    import forge_deck
except ImportError:  # the wheel isn't built into this environment
    forge_deck = None

# Keep aligned with QUESTION_TYPES in libs/shared/src/lib/constants.ts.
QUESTION_TYPES = ["mcq", "multi_select", "true_false", "ordering", "matching", "fill_in"]


# Where a quiz picture or read-aloud clip may live: an uploaded Forge file
# ("asset:<uuid>", which the apps swap for a short-lived signed link) or an https
# address. Anything else (javascript:, data:, plain http) is refused, because the
# learner's device loads these without asking.
MEDIA_REF = re.compile(r"^(asset:[0-9a-fA-F-]{36}|https://\S+)$")


def _media_ref(value: str) -> str:
    if not MEDIA_REF.match(value):
        raise serializers.ValidationError("Use an uploaded file (asset:<id>) or an https link.")
    return value


class MediaRefField(serializers.CharField):
    """`quizMediaRef` in libs/shared/src/lib/schemas/quiz.ts."""

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", 2000)
        super().__init__(**kwargs)
        self.validators.append(_media_ref)


class ImageSerializer(serializers.Serializer):
    """A picture on a question, an answer or a matching item (`quizImage`).

    Many Forge learners read little or not at all, so a question can show a photo and
    an answer can be a photo. `alt` is required: a screen reader says it, and so does
    the read-aloud button when an answer is a picture with no words.
    """

    src = MediaRefField()
    alt = serializers.CharField(max_length=300)


class OptionSerializer(serializers.Serializer):
    id = serializers.CharField(max_length=100)
    # Blank is fine when the option is a picture; `answerable_errors` checks that a
    # blank option does have one.
    text = serializers.CharField(allow_blank=True, max_length=2000)
    isCorrect = serializers.BooleanField(required=False)
    image = ImageSerializer(required=False)


class FeedbackSerializer(serializers.Serializer):
    correct = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    incorrect = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class QuestionSerializer(serializers.Serializer):
    """`quizQuestion` in libs/shared/src/lib/schemas/quiz.ts."""

    id = serializers.CharField(max_length=100)
    type = serializers.ChoiceField(choices=QUESTION_TYPES)
    prompt = serializers.CharField(max_length=5000)
    points = serializers.IntegerField(min_value=0, default=1)
    options = OptionSerializer(many=True, default=list)
    answerKey = serializers.ListField(child=serializers.CharField(), default=list)
    feedback = FeedbackSerializer(required=False)
    # A must-know question: getting it wrong fails the attempt whatever the score, the
    # way a critical miss fails a Forge game (life-safety items such as "eyewash first").
    critical = serializers.BooleanField(default=False)
    # The course objective it tests (e.g. "HAZCOM.4"). A drawn quiz spreads its
    # questions across objectives; see `draw`.
    objective = serializers.CharField(max_length=100, required=False, allow_blank=True)
    # A photo of what the question is about, and a recorded Coach Ray clip that reads
    # the question and its answers aloud (the device's own voice reads it otherwise).
    image = ImageSerializer(required=False)
    audio = MediaRefField(required=False)
    # Matching only: pictures for items, keyed by the item's text as `answerKey` spells
    # it. A pictured left item becomes a photo the learner drops the right label onto.
    matchingImages = serializers.DictField(child=ImageSerializer(), required=False)


class QuestionListSerializer(serializers.ListSerializer):
    child = QuestionSerializer()

    def validate(self, attrs):
        ids = [q["id"] for q in attrs]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Question ids must be unique.")
        return attrs


class MalformedQuiz(Exception):
    pass


def parse_questions(raw) -> list[dict]:
    """Validate stored questions; raises MalformedQuiz instead of grading bad data."""
    parsed = QuestionListSerializer(data=raw)
    if not isinstance(raw, list) or not parsed.is_valid():
        raise MalformedQuiz()
    return [dict(q) for q in parsed.validated_data]


class ResponseSerializer(serializers.Serializer):
    """A learner's answer to one question (`QuizResponse`)."""

    questionId = serializers.CharField(max_length=100)
    selectedOptionIds = serializers.ListField(
        child=serializers.CharField(max_length=200), required=False, max_length=200
    )
    text = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    order = serializers.ListField(
        child=serializers.CharField(max_length=100), required=False, max_length=200
    )


@dataclass(frozen=True)
class QuestionResult:
    questionId: str  # noqa: N815 (API field name)
    correct: bool
    awardedPoints: int  # noqa: N815
    critical: bool = False


@dataclass(frozen=True)
class Grade:
    earned_points: int
    total_points: int
    score_pct: int
    passed: bool
    per_question: list[QuestionResult]

    def per_question_json(self) -> list[dict]:
        # `critical` only appears on critical questions, so ordinary quizzes keep the
        # exact shape they always had.
        out = []
        for r in self.per_question:
            mark = asdict(r)
            if not mark["critical"]:
                del mark["critical"]
            out.append(mark)
        return out


def _rules():
    """`forge_deck` when its wheel has the quiz grader, else None (the Python fallback)."""
    if forge_deck is not None and hasattr(forge_deck, "grade_quiz"):
        return forge_deck
    return None


def _norm(s: str) -> str:
    return s.strip().lower()


def _same_set(a: list[str], b: list[str]) -> bool:
    return len(a) == len(b) and sorted(a) == sorted(b)


def _is_correct_py(question: dict, response: dict | None) -> bool:
    if not response:
        return False
    correct_ids = [o["id"] for o in question["options"] if o.get("isCorrect")]
    selected = response.get("selectedOptionIds") or []
    kind = question["type"]
    if kind in ("mcq", "true_false"):
        return len(selected) == 1 and selected[0] in correct_ids
    if kind == "multi_select":
        return _same_set(selected, correct_ids)
    if kind == "ordering":
        # answerKey is the option ids in the correct order.
        return list(response.get("order") or []) == list(question["answerKey"])
    if kind == "matching":
        # answerKey holds the correct "left:right" pairs.
        return _same_set(selected, question["answerKey"])
    if kind == "fill_in":
        text = response.get("text")
        return bool(text) and any(_norm(a) == _norm(text) for a in question["answerKey"])
    return False


def percent(earned: int, total: int) -> int:
    """Whole percent, halves up, exact (23 of 40 is 58): `quiz_percent` in the crate."""
    return (earned * 200 + total) // (2 * total) if total else 0


def _grade_py(questions: list[dict], responses: list[dict], pass_threshold: int) -> Grade:
    by_id = {r["questionId"]: r for r in responses}
    earned = total = 0
    results = []
    for q in questions:
        total += q["points"]
        correct = _is_correct_py(q, by_id.get(q["id"]))
        awarded = q["points"] if correct else 0
        earned += awarded
        results.append(QuestionResult(q["id"], correct, awarded))
    score = percent(earned, total)
    return Grade(earned, total, score, score >= pass_threshold, results)


def is_correct(question: dict, response: dict | None) -> bool:
    """Whether `response` answers `question` (a parsed question) correctly."""
    if not response:
        return False
    rules = _rules()
    if rules is None:
        return _is_correct_py(question, response)
    try:
        return rules.quiz_answer_correct(json.dumps(question), json.dumps(response))
    except rules.InvalidDeck:
        raise MalformedQuiz() from None


def grade(questions: list[dict], responses: list[dict], pass_threshold: int) -> Grade:
    """Grade an attempt. `questions` come from `parse_questions`, `responses` from
    `ResponseSerializer`. Raises MalformedQuiz if the grader refuses the quiz.

    The score comes from the Rust grader (or its Python copy). Critical questions are
    applied on top, here, so every grader version agrees: one wrong critical answer
    fails the attempt even at 100% of the rest. Each per-question result says whether
    the question was critical, so the player can say which one sank the attempt."""
    result = _grade_score(questions, responses, pass_threshold)
    critical = {q["id"] for q in questions if q.get("critical")}
    if not critical:
        return result
    marks = [
        QuestionResult(m.questionId, m.correct, m.awardedPoints, m.questionId in critical)
        for m in result.per_question
    ]
    missed = any(m.critical and not m.correct for m in marks)
    return Grade(
        result.earned_points,
        result.total_points,
        result.score_pct,
        result.passed and not missed,
        marks,
    )


def _grade_score(questions: list[dict], responses: list[dict], pass_threshold: int) -> Grade:
    rules = _rules()
    if rules is None:
        return _grade_py(questions, responses, pass_threshold)
    try:
        raw = json.loads(
            rules.grade_quiz(json.dumps(questions), json.dumps(responses), pass_threshold)
        )
    except rules.InvalidDeck:
        raise MalformedQuiz() from None
    return Grade(
        raw["earnedPoints"],
        raw["totalPoints"],
        raw["scorePct"],
        raw["passed"],
        [
            QuestionResult(m["questionId"], m["correct"], m["awardedPoints"])
            for m in raw["perQuestion"]
        ],
    )


def _stable_shuffle(question_id: str, items: list[str]) -> list[str]:
    """The same order on every load (so a learner's arrangement survives a reload), but
    not the authored one, which for ordering questions is often the answer itself."""
    shuffled = sorted(
        items, key=lambda x: hashlib.sha256(f"{question_id}\x00{x}".encode()).hexdigest()
    )
    if len(shuffled) > 1 and shuffled == items:
        shuffled = shuffled[1:] + shuffled[:1]
    return shuffled


def split_pair(pair: str) -> tuple[str, str]:
    """A matching answer-key entry "left:right", split at the first colon."""
    left, _, right = pair.partition(":")
    return left, right


def public_question(question: dict) -> dict:
    """A question as learners see it: no correct flags, answer key or feedback.

    Ordering items come in a stable shuffle. Matching questions carry their two
    columns: `left` in authored order and `right` shuffled; a learner answers with
    "left:right" strings in `selectedOptionIds`.
    """
    options = []
    for o in question["options"]:
        option = {"id": o["id"], "text": o["text"]}
        if o.get("image"):
            option["image"] = dict(o["image"])
        options.append(option)
    public = {
        "id": question["id"],
        "type": question["type"],
        "prompt": question["prompt"],
        "points": question["points"],
        "options": options,
    }
    # Pictures and the read-aloud clip go to learners as authored. Neither is the
    # answer: which picture is right stays on the server like every other answer key.
    if question.get("image"):
        public["image"] = dict(question["image"])
    if question.get("audio"):
        public["audio"] = question["audio"]
    if question.get("critical"):
        # Learners are told which questions they must get right, as games brief their
        # critical steps up front. It isn't the answer, only how much it matters.
        public["critical"] = True
    if question["type"] == "ordering":
        by_id = {o["id"]: o for o in options}
        order = _stable_shuffle(question["id"], [o["id"] for o in options])
        public["options"] = [by_id[i] for i in order]
    elif question["type"] == "matching":
        pairs = [split_pair(p) for p in question["answerKey"]]
        left = list(dict.fromkeys(a for a, _ in pairs))
        right = list(dict.fromkeys(b for _, b in pairs))
        public["matching"] = {"left": left, "right": _stable_shuffle(question["id"], right)}
        # Only pictures for items that are on screen, so a stale key can't leak an
        # old pairing.
        shown = set(left) | set(right)
        images = {
            k: dict(v) for k, v in (question.get("matchingImages") or {}).items() if k in shown
        }
        if images:
            public["matching"]["images"] = images
    return public


def draw(questions: list[dict], count: int | None, seed: str) -> list[dict]:
    """The questions one attempt asks, when the quiz is a bank (`Quiz.draw_count`).

    - Every critical question is always asked: a learner can't pass by luck of the
      draw without the life-safety ones.
    - The rest are taken one objective at a time, round robin, so a 15-of-40 draw
      covers every objective before it repeats one.
    - The order within each objective comes from a hash of `seed`, so the same
      attempt always gets the same questions (a reload, or the server grading what
      the learner saw) and the next attempt gets different ones.

    The questions come back in bank order, so lessons read in a sensible sequence.
    """
    if not count or count >= len(questions):
        return list(questions)

    def key(q: dict) -> str:
        return hashlib.sha256(f"{seed}\x00{q['id']}".encode()).hexdigest()

    chosen = {q["id"] for q in questions if q.get("critical")}
    pools: dict[str, list[dict]] = {}
    for q in sorted((q for q in questions if q["id"] not in chosen), key=key):
        pools.setdefault(q.get("objective") or "", []).append(q)
    objectives = sorted(pools, key=lambda o: key({"id": f"objective:{o}"}))
    while len(chosen) < count and any(pools.values()):
        for objective in objectives:
            if pools[objective] and len(chosen) < count:
                chosen.add(pools[objective].pop(0)["id"])
    return [q for q in questions if q["id"] in chosen]


def draw_seed(enrollment_id, cycle: int, attempt_number: int) -> str:
    """The seed for one attempt's draw: the learner's enrollment, the training cycle
    (a yearly refresher starts a new one) and which try this is within it."""
    return f"{enrollment_id}:{cycle}:{attempt_number}"
