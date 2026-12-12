"""Build final_exam/i18n/<lang>/course.json from the translated lesson exam banks.

    python backend/data/library/courses/forge-manufacturing/build_final_exam_i18n.py es-MX

Run build_final_exam.py first. Each final-exam question keeps its English id and option
order; prompt, options and feedback come from the same item in the lesson's
i18n/<lang>/exam-bank.json. The frame text (title, description) is per language below.
"""

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANG = sys.argv[1] if len(sys.argv) > 1 else "es-MX"
assert LANG == "es-MX", "Add this language's frame text first."
man = json.loads((HERE / "manifest.json").read_text())
lib = HERE.parent.parent / man["library"]
en = json.loads((HERE / "final_exam/course.json").read_text())
banks = {}
for name in man["lessons"]:
    e = json.loads((lib / name / "exam-bank.json").read_text())["items"]
    s = json.loads((lib / name / "i18n" / LANG / "exam-bank.json").read_text())["items"]
    assert len(e) == len(s)
    for a, b in zip(e, s, strict=True):
        assert a["id"] == b["id"]
        banks[a["id"]] = (a, b)
out = copy.deepcopy(en)
TITLE = "Forge Manufactura · Examen final"
out["title"] = TITLE
out["description"] = (
    "El examen final de Forge Manufactura: 50 preguntas de las 14 lecciones "
    "(30 de las seis lecciones obligatorias, 20 de las ocho optativas). "
    "Calificación aprobatoria: 80%. Armado a partir de los bancos de examen de las lecciones "
    "con build_final_exam.py."
)
out["summary"] = "50 preguntas de las 14 lecciones. Saca 80% o más para aprobar."
out["review"]["notes"] = (
    "Tomado de los bancos de examen en español de las lecciones (borradores para revisión "
    "por un hablante nativo y un profesional de seguridad)."
)
out["quiz"]["title"] = TITLE
out["modules"][0]["title"] = "Examen final"
out["modules"][0]["lessons"][0]["title"] = TITLE
for q in out["quiz"]["questions"]:
    a, b = banks[q["id"]]
    q["prompt"] = b["prompt"]
    q["feedback"] = copy.deepcopy(b["feedback"])
    en_texts = [o["text"] for o in a["options"]]
    for o in q["options"]:
        i = en_texts.index(o["text"])
        assert bool(a["options"][i].get("isCorrect")) == bool(o.get("isCorrect"))
        o["text"] = b["options"][i]["text"]
dst = HERE / "final_exam/i18n" / LANG
dst.mkdir(parents=True, exist_ok=True)
text = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
(dst / "course.json").write_text(text, encoding="utf-8")
print("wrote", dst / "course.json", len(out["quiz"]["questions"]))
