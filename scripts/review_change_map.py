"""Read-only change locator for director review; never creates approval evidence."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
from pathlib import Path


KINDS = ("prompts", "segmentation", "continuity", "asset_mapping")


def segment_id(value):
    # Reject floats/bools and aliases with non-numeric suffixes instead of rounding.
    if isinstance(value, bool) or not re.fullmatch(r"S?0*[1-9][0-9]*", str(value)):
        raise ValueError(f"Invalid segment ID: {value!r}")
    return int(str(value).lstrip("S"))


def read_file(path):
    raw = path.read_bytes()
    return raw, {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest()}


def index_rows(doc, kind):
    key = "prompts" if kind == "prompts" else "segments"
    rows = doc[key]
    indexed = {}
    if kind == "asset_mapping":
        if not isinstance(rows, dict):
            raise ValueError("asset_mapping.segments must be an object")
        items = rows.items()
    else:
        if not isinstance(rows, list):
            raise ValueError(f"{kind}.{key} must be a list")
        id_key = "segment_id" if kind == "prompts" else "id"
        items = ((row[id_key], row) for row in rows)
    for value, row in items:
        sid = segment_id(value)
        if sid in indexed:
            raise ValueError(f"Duplicate segment {sid} in {kind}")
        if kind == "prompts" and (
            not isinstance(row.get("prompt_text"), str) or not row["prompt_text"].strip()
        ):
            raise ValueError(f"S{sid:03}: inline prompt_text required; external prompt files are not verified")
        if kind == "asset_mapping" and not isinstance(row, list):
            raise ValueError(f"S{sid:03}: asset mapping must be an ordered list")
        indexed[sid] = row
    if not indexed:
        raise ValueError(f"Empty {kind}")
    return indexed, {k: v for k, v in doc.items() if k != key}


def load_snapshot(descriptor):
    descriptor = Path(descriptor).resolve()
    raw, source = read_file(descriptor)
    spec = json.loads(raw.decode("utf-8-sig"))
    unknown = set(spec) - set(KINDS) - {"context_files"}
    if unknown:
        raise ValueError(f"Unknown snapshot fields: {sorted(unknown)}")
    rows, metadata, sources = {}, {}, {"descriptor": source}
    for kind in KINDS:
        path = (descriptor.parent / spec[kind]).resolve()
        raw, sources[kind] = read_file(path)
        rows[kind], metadata[kind] = index_rows(json.loads(raw.decode("utf-8-sig")), kind)
    ids = set(rows["prompts"])
    for kind in KINDS:
        if set(rows[kind]) != ids:
            raise ValueError(f"{kind} segment coverage differs from prompts in {descriptor}")
    contexts = {}
    for name, value in spec.get("context_files", {}).items():
        _, contexts[name] = read_file((descriptor.parent / value).resolve())
    return {"rows": rows, "metadata": metadata, "sources": sources, "contexts": contexts}


def compare(before, after):
    old_ids = set(before["rows"]["prompts"])
    new_ids = set(after["rows"]["prompts"])
    changes = []
    for sid in sorted(old_ids | new_ids):
        reasons = [kind for kind in KINDS
                   if before["rows"][kind].get(sid) != after["rows"][kind].get(sid)]
        if not reasons:
            continue
        old = before["rows"]["prompts"].get(sid, {})
        new = after["rows"]["prompts"].get(sid, {})
        changes.append({
            "segment_id": sid,
            "change": "added" if sid not in old_ids else "removed" if sid not in new_ids else "modified",
            "changed_inputs": reasons,
            "prompt_sha256_before": hashlib.sha256(old["prompt_text"].encode("utf-8")).hexdigest() if old else None,
            "prompt_sha256_after": hashlib.sha256(new["prompt_text"].encode("utf-8")).hexdigest() if new else None,
            "prompt_diff": "\n".join(difflib.unified_diff(
                old.get("prompt_text", "").splitlines(), new.get("prompt_text", "").splitlines(),
                fromfile=f"before/S{sid:03}", tofile=f"after/S{sid:03}", lineterm="")),
        })
    changed_ids = {row["segment_id"] for row in changes}
    # Union of both sequences also highlights the neighbours of removed segments.
    neighbours = set()
    for sequence in (sorted(old_ids), sorted(new_ids)):
        for i, sid in enumerate(sequence):
            if sid in changed_ids:
                neighbours.update(sequence[max(0, i - 1):i + 2])
    context_names = sorted(set(before["contexts"]) | set(after["contexts"]))
    contexts = []
    for name in context_names:
        old, new = before["contexts"].get(name), after["contexts"].get(name)
        contexts.append({"name": name, "before": old, "after": new,
                         "bytes_changed": old is None or new is None or old["sha256"] != new["sha256"]})
    return {
        "purpose": "CHANGE_LOCATOR_ONLY",
        "before_sources": before["sources"], "after_sources": after["sources"],
        "before_segment_count": len(old_ids), "after_segment_count": len(new_ids),
        "segment_membership_changed": old_ids != new_ids,
        "changes": changes,
        "adjacent_attention": sorted((neighbours & new_ids) - changed_ids),
        "top_level_metadata_changed": [kind for kind in KINDS if before["metadata"][kind] != after["metadata"][kind]],
        "context_file_comparisons": contexts,
        "all_current_segments_require_independent_review": sorted(new_ids),
        "limits": [
            "No approval, score, CUT evidence, or review snapshot is created or reused.",
            "Adjacency is only an attention hint, not the full dependency or impact boundary.",
            "Global context completeness and meaning are NOT verified, even when supplied files have equal hashes.",
            "Referenced asset file contents/existence are NOT checked; only mapping records are compared.",
            "Current script, state, assets, policy and cross-scene continuity still require independent review.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True, help="JSON descriptor of the earlier immutable input files")
    parser.add_argument("--after", type=Path, required=True, help="JSON descriptor of the current immutable input files")
    parser.add_argument("--out", type=Path, help="New JSON report path; existing reports are never overwritten")
    args = parser.parse_args(argv)
    try:
        report = compare(load_snapshot(args.before), load_snapshot(args.after))
        encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            # Exclusive creation also prevents clobbering an input passed as --out.
            with args.out.open("x", encoding="utf-8") as stream:
                stream.write(encoded)
            print(f"{len(report['changes'])} changed segments; report: {args.out}")
        else:
            print(encoded)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(2, f"Change map not produced: {exc}\n")


if __name__ == "__main__":
    main()
