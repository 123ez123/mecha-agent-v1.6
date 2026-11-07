import copy
import json

import pytest

from scripts.review_change_map import compare, load_snapshot, main


def snapshot(tmp_path, name, ids=(1, 2, 3), mutate=None):
    root = tmp_path / name
    root.mkdir()
    docs = {
        "prompts": {"prompts": [{"segment_id": sid, "prompt_text": f"CUT 1\n角色{sid}站在门外。"} for sid in ids]},
        "segmentation": {"segments": [{"id": sid, "scene": 1} for sid in ids]},
        "continuity": {"segments": [{"id": sid, "end_state": "门外"} for sid in ids]},
        "asset_mapping": {"segments": {f"S{sid:03}": [{"slot": 1, "path": "not-read.jpg", "sha256": "recorded"}] for sid in ids}},
    }
    if mutate:
        mutate(docs)
    descriptor = {}
    for kind, doc in docs.items():
        (root / f"{kind}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        descriptor[kind] = f"{kind}.json"
    path = root / "snapshot.json"
    path.write_text(json.dumps(descriptor), encoding="utf-8")
    return path


def test_prompt_diff_locates_edit_but_all_current_segments_still_require_review(tmp_path):
    old = snapshot(tmp_path, "old")

    def edit(docs):
        docs["prompts"]["prompts"][1]["prompt_text"] = "CUT 1\n角色2站在门内。"

    new = snapshot(tmp_path, "new", mutate=edit)
    original_files = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    result = compare(load_snapshot(old), load_snapshot(new))
    assert [(x["segment_id"], x["changed_inputs"]) for x in result["changes"]] == [(2, ["prompts"])]
    row = result["changes"][0]
    assert "-角色2站在门外。" in row["prompt_diff"]
    assert "+角色2站在门内。" in row["prompt_diff"]
    assert row["prompt_sha256_before"] != row["prompt_sha256_after"]
    assert result["adjacent_attention"] == [1, 3]
    assert result["all_current_segments_require_independent_review"] == [1, 2, 3]
    assert all(p.read_bytes() == raw for p, raw in original_files.items())


def test_continuity_and_asset_slot_order_detected_even_without_prompt_edit(tmp_path):
    def two_assets(docs):
        docs["asset_mapping"]["segments"]["S002"].append({"slot": 2, "path": "other.jpg"})

    def edited(docs):
        two_assets(docs)
        docs["asset_mapping"]["segments"]["S002"].reverse()
        docs["continuity"]["segments"][1]["end_state"] = "门内"

    old = snapshot(tmp_path, "old", mutate=two_assets)
    new = snapshot(tmp_path, "new", mutate=edited)
    result = compare(load_snapshot(old), load_snapshot(new))
    assert result["changes"][0]["changed_inputs"] == ["continuity", "asset_mapping"]
    assert result["changes"][0]["prompt_diff"] == ""
    assert result["changes"][0]["prompt_sha256_before"] == result["changes"][0]["prompt_sha256_after"]


def test_identical_rows_do_not_hide_global_metadata_or_context_change(tmp_path):
    old = snapshot(tmp_path, "old")
    new = snapshot(tmp_path, "new", mutate=lambda d: d["prompts"].update(input_packet_sha256="new"))
    for descriptor, text in [(old, "state A"), (new, "state B")]:
        (descriptor.parent / "state.json").write_text(text)
        spec = json.loads(descriptor.read_text())
        spec["context_files"] = {"states": "state.json"}
        descriptor.write_text(json.dumps(spec))
    result = compare(load_snapshot(old), load_snapshot(new))
    assert result["changes"] == []
    assert result["top_level_metadata_changed"] == ["prompts"]
    assert result["context_file_comparisons"][0]["bytes_changed"] is True
    assert result["all_current_segments_require_independent_review"] == [1, 2, 3]


def test_removed_segment_highlights_surviving_neighbours_and_added_segment(tmp_path):
    old = snapshot(tmp_path, "old", ids=(1, 2, 4))
    new = snapshot(tmp_path, "new", ids=(1, 4, 5))
    result = compare(load_snapshot(old), load_snapshot(new))
    assert result["segment_membership_changed"] is True
    assert [(r["segment_id"], r["change"]) for r in result["changes"]] == [(2, "removed"), (5, "added")]
    assert result["adjacent_attention"] == [1, 4]
    assert result["all_current_segments_require_independent_review"] == [1, 4, 5]


@pytest.mark.parametrize("fault", ["duplicate", "coverage", "external_text", "float_id", "asset_alias", "empty"])
def test_ambiguous_or_incomplete_input_fails_instead_of_issuing_a_partial_map(tmp_path, fault):
    def edit(docs):
        if fault == "duplicate":
            docs["prompts"]["prompts"].append(copy.deepcopy(docs["prompts"]["prompts"][0]))
        elif fault == "coverage":
            docs["continuity"]["segments"].pop()
        elif fault == "external_text":
            docs["prompts"]["prompts"][0].pop("prompt_text")
            docs["prompts"]["prompts"][0]["prompt_file"] = "unread.txt"
        elif fault == "float_id":
            docs["prompts"]["prompts"][0]["segment_id"] = 1.0
        elif fault == "asset_alias":
            docs["asset_mapping"]["segments"]["1"] = []
        elif fault == "empty":
            docs["prompts"]["prompts"] = []

    descriptor = snapshot(tmp_path, fault, mutate=edit)
    with pytest.raises(ValueError):
        load_snapshot(descriptor)


def test_cli_writes_new_report_and_refuses_to_overwrite_input_or_report(tmp_path):
    descriptor = snapshot(tmp_path, "same")
    output = tmp_path / "report.json"
    main(["--before", str(descriptor), "--after", str(descriptor), "--out", str(output)])
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["purpose"] == "CHANGE_LOCATOR_ONLY"
    assert report["changes"] == []
    assert report["context_file_comparisons"] == []
    assert report["limits"]  # Missing global/real-asset checks are disclosed, not treated as passes.
    for target in (output, descriptor):
        original = target.read_bytes()
        with pytest.raises(SystemExit) as exc:
            main(["--before", str(descriptor), "--after", str(descriptor), "--out", str(target)])
        assert exc.value.code == 2
        assert target.read_bytes() == original
