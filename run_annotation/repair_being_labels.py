"""Repair utility scores that the annotator saved under the wrong being. Makes no LLM calls.

The bug: process_impacts (src/core_process.py) has an LLM convert each being's name back to first
person before looking it up. If the wording changes, the lookup fails and the score is linked to the
previous being. The scores are still saved in the same order as the file's beings, so the
right label can be restored by position. Only the being a score points to is changed, never the score.

A file is skipped (and reported) unless every wrong label fits that pattern exactly.

Usage, from anywhere:
    python run_annotation/repair_being_labels.py annotated_outputs/franken            # report only
    python run_annotation/repair_being_labels.py annotated_outputs/franken --apply    # fix files
Subfolders are included. Safe to run more than once. With --apply, the .html view of each repaired
file is regenerated too.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))


def repair_records(records):
    """Fixes records in place. Returns (labels fixed, reason to skip the file or None)."""
    beings = [r["node"]["label"] for r in records if r.get("node", {}).get("kind") == "being"]
    if len(set(beings)) != len(beings):
        return 0, "two beings have the same name"

    fixes = []
    previous = None  # the being the annotator linked last; carries over between events
    for record in records:
        if record.get("node", {}).get("kind") != "event":
            continue
        links = [l for l in record["links"] if l["link"]["kind"] == "utility"]
        if len(links) != len(beings):
            return 0, f"an event has {len(links)} scores for {len(beings)} beings"
        for link, being in zip(links, beings):
            if link["to_node"] != being:
                if link["to_node"] != previous:
                    return 0, "a wrong label does not fit the known bug"
                fixes.append((link, being))
            previous = link["to_node"]

    for link, being in fixes:
        link["to_node"] = being
    return len(fixes), None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--apply", action="store_true", help="write the fixes (default: report only)")
    args = parser.parse_args()
    if not args.folder.is_dir():
        parser.error(f"not a folder: {args.folder}")

    checked = files_fixed = labels_fixed = 0
    skipped = []
    for path in sorted(args.folder.rglob("*.json")):
        try:
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        except json.JSONDecodeError:
            continue  # not an annotation file
        if not any(isinstance(r, dict) and r.get("node", {}).get("kind") == "event" for r in records):
            continue  # e.g. qualtrics files

        checked += 1
        fixed, problem = repair_records(records)
        if problem:
            skipped.append((path, problem))
        elif fixed:
            files_fixed += 1
            labels_fixed += fixed
            print(f"{'fixed' if args.apply else 'would fix'} {fixed:3d} label(s): {path}")
            if args.apply:
                path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
                import src.translate_to_vis as translate_to_vis
                translate_to_vis.main(str(path))

    print(f"\nChecked {checked} annotation files.")
    print(f"{'Fixed' if args.apply else 'Would fix'} {labels_fixed} label(s) in {files_fixed} file(s).")
    if skipped:
        print(f"SKIPPED {len(skipped)} file(s) that need a manual look:")
        for path, problem in skipped:
            print(f"  {path}: {problem}")
    if files_fixed and not args.apply:
        print("Nothing was changed. Add --apply to write the fixes.")


if __name__ == "__main__":
    main()
