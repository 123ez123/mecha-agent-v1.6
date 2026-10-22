"""Read-only shot-density inventory for a directory of finished prompts.

This flags material for director review; it does not grade generated video.
"""

import argparse
import json
import re
from pathlib import Path


SHOT = re.compile(r"(?m)^(\d+(?:\.\d+)?)s[–-](\d+(?:\.\d+)?)s\s+—\s+(?:CUT\s+\d+|唯一连续镜头)")
SPEC = re.compile(r"(\d+)\s*个镜头；总时长\s*(\d+(?:\.\d+)?)\s*秒")


def scene_set(value):
    return {int(item) for item in value.split(",") if item.strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt_dir", type=Path)
    parser.add_argument("--plan", type=Path, help="Optional AUTHORED_PLAN.json with id/scene fields")
    parser.add_argument("--action-scenes", default="")
    parser.add_argument("--comedy-scenes", default="")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()

    plans = {}
    if args.plan:
        plans = {int(row["id"]): row for row in json.loads(args.plan.read_text(encoding="utf-8"))}
    action_scenes = scene_set(args.action_scenes)
    comedy_scenes = scene_set(args.comedy_scenes)
    rows = []
    for path in sorted(args.prompt_dir.glob("S[0-9][0-9][0-9].txt")):
        segment_id = int(path.stem[1:])
        prompt = path.read_text(encoding="utf-8")
        spec = SPEC.search(prompt)
        shots = [(float(a), float(b)) for a, b in SHOT.findall(prompt)]
        if not spec or not shots:
            raise ValueError(f"Cannot read duration/shot timecodes from {path}")
        scene = plans.get(segment_id, {}).get("scene")
        kind = "action" if scene in action_scenes else "comedy" if scene in comedy_scenes else "other"
        durations = [round(b - a, 2) for a, b in shots]
        camera = prompt.split("光学与景别\n", 1)[-1].split("动作\n", 1)[0]
        row = {
            "segment": f"S{segment_id:03d}", "scene": scene, "kind": kind,
            "seconds": float(spec.group(2)), "declared_shots": int(spec.group(1)),
            "shot_seconds": durations,
            "pov": bool(re.search(r"POV|主观视角|第一人称视角", camera, re.I)),
            "fpv": bool(re.search(r"FPV|第一人称飞行视角|机体第一人称跟随", camera, re.I)),
            "review_flags": [],
        }
        if (len(shots) != row["declared_shots"] or abs(shots[0][0]) > .05
                or abs(shots[-1][1] - row["seconds"]) > .05
                or any(abs(shots[i][1] - shots[i + 1][0]) > .05 for i in range(len(shots) - 1))):
            row["review_flags"].append("timecode_mismatch")
        if kind == "action" and max(durations) > 4:
            row["review_flags"].append("action_shot_over_4s")
        if kind == "comedy" and len(shots) == 1 and durations[0] > 8:
            row["review_flags"].append("comedy_single_shot_over_8s")
        rows.append(row)

    groups = {}
    for kind in ("all", "action", "comedy", "other"):
        subset = rows if kind == "all" else [row for row in rows if row["kind"] == kind]
        if not subset:
            continue
        total_seconds = sum(row["seconds"] for row in subset)
        total_shots = sum(row["declared_shots"] for row in subset)
        groups[kind] = {
            "segments": len(subset), "seconds": total_seconds, "shots": total_shots,
            "seconds_per_shot": round(total_seconds / total_shots, 2),
            "pov_segments": sum(row["pov"] for row in subset),
            "fpv_segments": sum(row["fpv"] for row in subset),
            "flagged_segments": [row["segment"] for row in subset if row["review_flags"]],
        }
    report = {"note": "Prompt-plan inventory only; thresholds are review cues, not pass/fail or proof of video motion.",
              "groups": groups, "segments": rows}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(groups, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
