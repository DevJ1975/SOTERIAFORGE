"""Generate the man lift models with Tripo (Jay picked AI 3D on 2026-12-16).

Usage: TRIPO_API_KEY=... python3 tripo_models.py <out dir> [name ...]

Why a script: Tripo charges per task, so each model is asked for once and the task id
is written to <out dir>/<name>.task.json. A re-run polls that saved task instead of
starting (and paying for) a new one. Delete the .task.json only when you really want
a fresh take.

Tripo returns one fused mesh. The sim splits it in code: the chassis stays as the
model, and the moving parts (boom sections, scissor stack, platform) are rebuilt from
tubes and boxes in make_layouts.py so they can move and be inspected part by part.
No real brand names go in the prompts: a JLG or Genie logo would be a trademark problem.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

API = "https://api.tripo3d.ai/v2/openapi/task"

PROMPTS = {
    "boom-lift": (
        "Photoreal articulating boom lift aerial work platform on a construction site, "
        "unbranded, yellow-orange painted steel, four large rough-terrain tyres, "
        "turntable with counterweight, folded articulating boom in stowed travel "
        "position, small steel basket with guardrails and a control box, scuffs and "
        "light dust, no logos or text, real-world scale about 7 m long"
    ),
    "scissor-lift": (
        "Photoreal electric slab scissor lift, unbranded, blue-grey painted steel, "
        "stowed position, scissor stack folded down, platform with full guardrails, "
        "midrails and a swing gate, small solid tyres, pothole guards, light wear, "
        "no logos or text, real-world scale about 2.5 m long"
    ),
}


def call(req):
    req.add_header("Authorization", f"Bearer {os.environ['TRIPO_API_KEY']}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def run(out: Path, name: str) -> None:
    saved = out / f"{name}.task.json"
    if saved.exists():
        task_id = json.loads(saved.read_text())["task_id"]
    else:
        body = json.dumps({"type": "text_to_model", "prompt": PROMPTS[name], "pbr": True}).encode()
        task_id = call(urllib.request.Request(API, data=body, method="POST"))["data"]["task_id"]
        saved.write_text(json.dumps({"task_id": task_id, "prompt": PROMPTS[name]}, indent=2))
    while True:
        data = call(urllib.request.Request(f"{API}/{task_id}"))["data"]
        if data["status"] in ("success", "failed", "cancelled", "banned", "expired"):
            break
        time.sleep(8)
    if data["status"] != "success":
        sys.exit(f"{name}: Tripo task {task_id} ended {data['status']}")
    url = (data.get("output") or {}).get("pbr_model") or (data.get("output") or {}).get("model")
    urllib.request.urlretrieve(url, out / f"{name}.glb")
    print("wrote", out / f"{name}.glb")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for n in sys.argv[2:] or list(PROMPTS):
        run(out, n)
