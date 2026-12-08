#!/usr/bin/env python3
"""Build a deterministic utt2speakers map from dataset annotations."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.prepare_alimeeting_data import find_dir, get_spk_from_tier_far, parse_textgrid
from tools.speaker_presence import parse_chime_time, read_mapping, speech_like, write_utt2speakers


def get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build utterance-to-speaker-set metadata")
    parser.add_argument("--dataset", choices=("chime6", "alimeeting"), required=True)
    parser.add_argument("--prepared-dir", required=True)
    parser.add_argument("--raw-dir", default=None)
    parser.add_argument("--transcriptions-dir", default=None)
    parser.add_argument("--split", default="dev")
    parser.add_argument("--min-dur", type=float, default=3.0)
    return parser.parse_args()


def find_chime_transcriptions(raw_dir: Path, split: str) -> Path:
    expected = (
        raw_dir / "transcriptions" / split,
        raw_dir / "transcriptions" / "transcriptions" / split,
        raw_dir / "CHiME6" / "transcriptions" / split,
        raw_dir / "CHiME6_transcriptions" / "transcriptions" / split,
    )
    for candidate in expected:
        if candidate.is_dir() and any(candidate.glob("*.json")):
            return candidate
    matches = sorted(
        path
        for path in raw_dir.rglob(split)
        if path.is_dir()
        and path.parent.name == "transcriptions"
        and any(path.glob("*.json"))
    )
    if matches:
        return matches[0]
    raise FileNotFoundError(f"Cannot find CHiME-6 {split} transcriptions under {raw_dir}")


def build_chime6(prepared_dir: Path, transcriptions_dir: Path) -> dict[str, set[str]]:
    speaker_intervals: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    for json_path in sorted(transcriptions_dir.glob("*.json")):
        rows = json.loads(json_path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError(f"Unexpected CHiME-6 annotation structure in {json_path}")
        for row in rows:
            speaker = str(row.get("speaker", "")).strip()
            if not speaker or not speech_like(str(row.get("words", ""))):
                continue
            start = parse_chime_time(row["start_time"])
            end = parse_chime_time(row["end_time"])
            if end > start:
                speaker_intervals[json_path.stem].append((start, end, speaker))

    manifest_path = prepared_dir / "chime6_manifest.csv"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing CHiME-6 manifest: {manifest_path}")

    result: dict[str, set[str]] = {}
    with manifest_path.open("r", encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            primary = row["speaker_id"]
            start = float(row["start"])
            end = float(row["end"])
            result[row["wearable_utt"]] = {primary}
            active = {
                speaker
                for other_start, other_end, speaker in speaker_intervals[row["session_id"]]
                if min(end, other_end) > max(start, other_start)
            }
            result[row["array_utt"]] = active | {primary}
    return result


def locate_far_textgrid_dir(raw_dir: Path) -> Path:
    far_textgrids = find_dir(
        raw_dir,
        "Test_Ali/Test_Ali_far/textgrid_dir",
        "Test_Ali_far/textgrid_dir",
    )
    if far_textgrids is None:
        raise FileNotFoundError(f"Cannot find AliMeeting far-field TextGrids under {raw_dir}")
    return far_textgrids


def build_alimeeting(
    prepared_dir: Path,
    raw_dir: Path,
    min_duration: float,
) -> dict[str, set[str]]:
    utt2spk = read_mapping(prepared_dir / "utt2spk")
    utt2channel = read_mapping(prepared_dir / "utt2channel")
    far_textgrids = locate_far_textgrid_dir(raw_dir)

    far_segments: dict[str, tuple[str, float, float, str]] = {}
    intervals_by_session: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    for textgrid_path in sorted(far_textgrids.glob("*.TextGrid")):
        session_id = textgrid_path.stem
        by_tier: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for tier_name, start, end, _text in parse_textgrid(textgrid_path):
            start = float(start)
            end = float(end)
            if end > start:
                by_tier[tier_name].append((start, end))
                intervals_by_session[session_id].append(
                    (start, end, get_spk_from_tier_far(tier_name))
                )

        for tier_name, intervals in by_tier.items():
            speaker = get_spk_from_tier_far(tier_name)
            segment_index = 0
            for start, end in intervals:
                if end - start < min_duration:
                    continue
                utterance_id = f"alimeeting_far_{speaker}_{session_id}_{segment_index:04d}"
                far_segments[utterance_id] = (session_id, start, end, speaker)
                segment_index += 1

    result: dict[str, set[str]] = {}
    for utterance_id, primary in utt2spk.items():
        channel = utt2channel.get(utterance_id)
        if channel == "near":
            result[utterance_id] = {primary}
            continue
        if channel != "far":
            raise ValueError(f"Unknown AliMeeting channel for {utterance_id}: {channel!r}")
        segment = far_segments.get(utterance_id)
        if segment is None:
            raise ValueError(f"No far-field TextGrid segment found for {utterance_id}")
        session_id, start, end, segment_speaker = segment
        active = {
            speaker
            for other_start, other_end, speaker in intervals_by_session[session_id]
            if min(end, other_end) > max(start, other_start)
        }
        result[utterance_id] = active | {primary, segment_speaker}
    return result


def main() -> None:
    args = get_args()
    prepared_dir = Path(args.prepared_dir).resolve()
    if args.dataset == "chime6":
        if args.transcriptions_dir:
            transcriptions_dir = Path(args.transcriptions_dir).resolve()
        elif args.raw_dir:
            transcriptions_dir = find_chime_transcriptions(Path(args.raw_dir).resolve(), args.split)
        else:
            raise ValueError("CHiME-6 requires --raw-dir or --transcriptions-dir")
        speakers = build_chime6(prepared_dir, transcriptions_dir)
    else:
        if not args.raw_dir:
            raise ValueError("AliMeeting requires --raw-dir")
        speakers = build_alimeeting(prepared_dir, Path(args.raw_dir).resolve(), args.min_dur)

    output_path = prepared_dir / "utt2speakers"
    write_utt2speakers(output_path, speakers)
    print(f"[Speaker presence] Wrote {len(speakers)} utterances to {output_path}")


if __name__ == "__main__":
    main()
