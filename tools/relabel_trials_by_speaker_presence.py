#!/usr/bin/env python3
"""Relabel fixed trial pairs using enrollment-speaker presence in test audio."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.speaker_presence import read_mapping, read_utt2speakers


def get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Relabel trials without changing pair order")
    parser.add_argument("--trials", required=True)
    parser.add_argument("--utt2spk", required=True)
    parser.add_argument("--utt2speakers", required=True)
    parser.add_argument("--utt2channel", default=None)
    parser.add_argument("--enrollment-channel", default=None)
    parser.add_argument("--test-channel", default=None)
    parser.add_argument(
        "--enrollment-side",
        choices=("first", "second"),
        default="first",
        help="Enrollment side when channel constraints are not supplied",
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--pair-metadata", default=None)
    parser.add_argument("--output-pair-metadata", default=None)
    parser.add_argument("--output-stats", default=None)
    parser.add_argument("--stats", default=None, help="Update an existing preparation stats JSON")
    return parser.parse_args()


def resolve_roles(
    utt1: str,
    utt2: str,
    utt2channel: dict[str, str] | None,
    enrollment_channel: str | None,
    test_channel: str | None,
    enrollment_side: str,
) -> tuple[str, str]:
    if (enrollment_channel is None) != (test_channel is None):
        raise ValueError("--enrollment-channel and --test-channel must be supplied together")
    if enrollment_channel is not None:
        if utt2channel is None:
            raise ValueError("--utt2channel is required when channel constraints are supplied")
        channel1 = utt2channel.get(utt1)
        channel2 = utt2channel.get(utt2)
        if channel1 == enrollment_channel and channel2 == test_channel:
            return utt1, utt2
        if channel2 == enrollment_channel and channel1 == test_channel:
            return utt2, utt1
        if channel1 == channel2 == enrollment_channel:
            return (utt1, utt2) if enrollment_side == "first" else (utt2, utt1)
        raise ValueError(
            f"Cannot identify enrollment/test roles for {utt1} ({channel1}) and "
            f"{utt2} ({channel2}); expected {enrollment_channel}/{test_channel}"
        )
    return (utt1, utt2) if enrollment_side == "first" else (utt2, utt1)


def label_for(
    enrollment_utt: str,
    test_utt: str,
    utt2spk: dict[str, str],
    utt2speakers: dict[str, set[str]],
) -> str:
    if enrollment_utt not in utt2spk:
        raise ValueError(f"Enrollment utterance {enrollment_utt} is missing from utt2spk")
    if test_utt not in utt2speakers:
        raise ValueError(f"Test utterance {test_utt} is missing from utt2speakers")
    return "target" if utt2spk[enrollment_utt] in utt2speakers[test_utt] else "nontarget"


def relabel_rows(
    trial_path: Path,
    utt2spk: dict[str, str],
    utt2speakers: dict[str, set[str]],
    utt2channel: dict[str, str] | None,
    enrollment_channel: str | None,
    test_channel: str | None,
    enrollment_side: str,
) -> tuple[list[tuple[str, str, str, str]], Counter]:
    rows: list[tuple[str, str, str, str]] = []
    changes = Counter()
    with trial_path.open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            fields = line.strip().split()
            if len(fields) != 4:
                raise ValueError(f"Expected four columns on row {line_number} of {trial_path}")
            utt1, utt2, old_label, condition = fields
            enrollment_utt, test_utt = resolve_roles(
                utt1,
                utt2,
                utt2channel,
                enrollment_channel,
                test_channel,
                enrollment_side,
            )
            new_label = label_for(enrollment_utt, test_utt, utt2spk, utt2speakers)
            rows.append((utt1, utt2, new_label, condition))
            changes[f"{old_label}->{new_label}"] += 1
    return rows, changes


def write_trials(path: Path, rows: list[tuple[str, str, str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output:
        for row in rows:
            output.write(" ".join(row) + "\n")


def relabel_metadata(
    input_path: Path,
    output_path: Path,
    utt2spk: dict[str, str],
    utt2speakers: dict[str, set[str]],
    utt2channel: dict[str, str] | None,
    enrollment_channel: str | None,
    test_channel: str | None,
    enrollment_side: str,
    trial_rows: list[tuple[str, str, str, str]],
) -> None:
    with input_path.open("r", encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise ValueError(f"Missing CSV header in {input_path}")
        metadata = list(reader)
        fieldnames = list(reader.fieldnames)

    for field in ("label", "condition", "speakers1", "speakers2"):
        if field not in fieldnames:
            fieldnames.append(field)

    trial_lookup: dict[tuple[str, str, str], list[tuple[str, str, str, str]]] = {}
    for trial_row in trial_rows:
        key = (trial_row[0], trial_row[1], trial_row[3])
        trial_lookup.setdefault(key, []).append(trial_row)

    for metadata_row in metadata:
        utt1 = metadata_row.get("utt1", "")
        utt2 = metadata_row.get("utt2", "")
        condition = metadata_row.get("condition", "")
        candidates = trial_lookup.get((utt1, utt2, condition), [])
        if not candidates and metadata_row.get("overlap_bucket"):
            candidates = trial_lookup.get((utt1, utt2, metadata_row["overlap_bucket"]), [])
        if not candidates:
            raise ValueError(f"Metadata pair not found in trials: {utt1} {utt2} {condition}")
        trial_row = candidates.pop(0)
        metadata_row["condition"] = trial_row[3]
        metadata_row["label"] = trial_row[2]

        enrollment_utt, test_utt = resolve_roles(
            utt1,
            utt2,
            utt2channel,
            enrollment_channel,
            test_channel,
            enrollment_side,
        )
        metadata_row["speakers1"] = ",".join(sorted(utt2speakers[enrollment_utt]))
        metadata_row["speakers2"] = ",".join(sorted(utt2speakers[test_utt]))

    unmatched_trials = sum(len(candidates) for candidates in trial_lookup.values())
    if unmatched_trials:
        raise ValueError(f"{unmatched_trials} trial rows are missing from metadata {input_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(metadata)


def update_stats(path: Path, rows: list[tuple[str, str, str, str]], changes: Counter) -> None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    labels = Counter(row[2] for row in rows)
    conditions: dict[str, Counter] = {}
    for _utt1, _utt2, label, condition in rows:
        conditions.setdefault(condition, Counter())[label] += 1

    payload["num_trials"] = len(rows)
    payload["target_count"] = labels.get("target", 0)
    payload["nontarget_count"] = labels.get("nontarget", 0)
    if "labels" in payload:
        payload["labels"] = dict(sorted(labels.items()))
    if "label_counts" in payload:
        payload["label_counts"] = dict(sorted(labels.items()))
    if "condition_counts" in payload:
        payload["condition_counts"] = {
            condition: sum(counts.values()) for condition, counts in sorted(conditions.items())
        }
    if isinstance(payload.get("trials"), dict):
        for condition, counts in conditions.items():
            if condition in payload["trials"]:
                payload["trials"][condition]["target_count"] = counts.get("target", 0)
                payload["trials"][condition]["nontarget_count"] = counts.get("nontarget", 0)
                payload["trials"][condition]["num_trials"] = sum(counts.values())
    payload["label_relabel_changes"] = dict(sorted(changes.items()))
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def main() -> None:
    args = get_args()
    trial_path = Path(args.trials).resolve()
    utt2spk = read_mapping(Path(args.utt2spk).resolve())
    utt2speakers = read_utt2speakers(Path(args.utt2speakers).resolve())
    utt2channel = read_mapping(Path(args.utt2channel).resolve()) if args.utt2channel else None
    rows, changes = relabel_rows(
        trial_path,
        utt2spk,
        utt2speakers,
        utt2channel,
        args.enrollment_channel,
        args.test_channel,
        args.enrollment_side,
    )
    write_trials(Path(args.output).resolve(), rows)

    if args.pair_metadata:
        if not args.output_pair_metadata:
            raise ValueError("--output-pair-metadata is required with --pair-metadata")
        relabel_metadata(
            Path(args.pair_metadata).resolve(),
            Path(args.output_pair_metadata).resolve(),
            utt2spk,
            utt2speakers,
            utt2channel,
            args.enrollment_channel,
            args.test_channel,
            args.enrollment_side,
            rows,
        )

    if args.stats:
        update_stats(Path(args.stats).resolve(), rows, changes)

    stats = {
        "input": str(trial_path),
        "output": str(Path(args.output).resolve()),
        "rows": len(rows),
        "changes": dict(sorted(changes.items())),
        "labels": dict(sorted(Counter(row[2] for row in rows).items())),
    }
    if args.output_stats:
        stats_path = Path(args.output_stats).resolve()
        stats_path.parent.mkdir(parents=True, exist_ok=True)
        stats_path.write_text(json.dumps(stats, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
