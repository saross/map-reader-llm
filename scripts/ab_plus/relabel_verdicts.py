"""Correct the labels of the verifier's verdicts in the published AB+ entries.

Changes labels, and adds one line where the summary had no verdict. Nothing
else in an entry is touched: the notes, quotations, and edits stay byte for
byte. Labels come from :func:`ab_plus.rendering.verdict_labels`, as in a new
render. The verdict files are in the working folder, which Git ignores, so this
runs only on a machine that has it.

Usage, from the repository's root (without ``--write`` it only says what it would do)::

    PYTHONPATH=scripts python scripts/ab_plus/relabel_verdicts.py --work FOLDER [--write]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from ab_plus.rendering import NO_SUMMARY_VERDICT, verdict_labels

HEADING = "## Independent verifier (advisory — flags only)"
VERDICT = re.compile(r"^- \*\*(?P<label>[^\n]+?): (?P<verdict>SUPPORTED|OVERREACH|UNSUPPORTED|"
                     r"NOT CHECKABLE)\*\* — ")

BY_HAND = {("trier_using_2019", "KP8 (not in the entry)"): "framing_hook",
           ("trier_using_2019", "KP9 (not in the entry)"): "summary",
           ("trier_using_2019", "KP10 (not in the entry)"): "positioning"}
"""Three notes that don't open with the field's name. They were told apart by the file's own edit
list (E8, E2 to E5, and E1), which quotes the same sentences and names their fields."""


def relabel(text: str, citekey: str, verdict: dict, n_points: int) -> tuple[str, list[str]]:
    """Return an entry with its labels corrected, and a line for each change.

    Args:
        text: The entry's Markdown.
        citekey: Its citekey.
        verdict: Its verdict file.
        n_points: How many key points it has.

    Raises:
        ValueError: The entry's verdicts aren't those of the file, one by one.
    """
    before, heading, section = text.partition(HEADING)
    points = verdict["per_point"]
    labels = [BY_HAND.get((citekey, label), label) for label in verdict_labels(points, n_points)]
    lines, changed, last = section.split("\n"), [], None
    waiting = list(zip(labels, points))
    for number, line in enumerate(lines):
        found = VERDICT.match(line)
        if not found or not waiting:
            continue
        label, point = waiting.pop(0)
        note = str(point.get("note", "")).strip().split("\n")[0]
        if found["verdict"] != point["verdict"] or line[found.end():] != note:
            raise ValueError(f"{citekey}: '{line[:60]}' is not the verdict in the file")
        last = number + str(point.get("note", "")).strip().count("\n")
        if found["label"] != label:
            changed.append(f"{found['label']} -> {label}")
            lines[number] = f"- **{label}{line[found.end('label'):]}"
    if not heading or waiting:
        raise ValueError(f"{citekey}: {len(waiting)} verdicts of the file are not in the entry")
    if "summary" not in labels and NO_SUMMARY_VERDICT not in lines:
        lines.insert(last + 1, NO_SUMMARY_VERDICT)
        changed.append("summary: no verdict")
    return before + heading + "\n".join(lines), changed


def main() -> int:
    """Relabel every entry that has a verdict file. Returns 0."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--entries", type=Path, default=Path("outputs/ab-plus"))
    parser.add_argument("--work", type=Path, required=True, help="the folder of verdict files")
    parser.add_argument("--write", action="store_true", help="write the entries")
    args = parser.parse_args()
    entries = {path.stem.casefold(): path for path in args.entries.glob("*.md")}
    relabelled = added = 0
    for file in sorted(args.work.glob("*.verdict.json")):
        citekey = file.name.removesuffix(".verdict.json")
        path = entries[citekey.casefold()]
        entry = json.loads(file.with_name(f"{citekey}.entry.json").read_text(encoding="utf-8"))
        text, changed = relabel(
            path.read_text(encoding="utf-8"), citekey,
            json.loads(file.read_text(encoding="utf-8")), len(entry["key_points"]),
        )
        if not changed:
            continue
        labels = [change for change in changed if "->" in change]
        relabelled, added = relabelled + bool(labels), added + (len(labels) < len(changed))
        print(f"{path.name}: {'; '.join(changed)}")
        if args.write:
            path.write_text(text, encoding="utf-8")
    print(f"-- {relabelled} entries relabelled, {added} given a line on the summary"
          f"{'' if args.write else ' (nothing written)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
