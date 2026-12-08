#!/usr/bin/env python3
"""Shared helpers for multi-speaker utterance metadata."""

from __future__ import annotations

from pathlib import Path


def read_mapping(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with path.open("r", encoding="utf-8") as source:
        for line in source:
            fields = line.strip().split(maxsplit=1)
            if len(fields) == 2:
                mapping[fields[0]] = fields[1]
    return mapping


def read_utt2speakers(path: Path) -> dict[str, set[str]]:
    mapping: dict[str, set[str]] = {}
    with path.open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            fields = line.strip().split(maxsplit=1)
            if len(fields) != 2:
                raise ValueError(f"Invalid utt2speakers row {line_number} in {path}")
            speakers = {speaker for speaker in fields[1].split(",") if speaker}
            if not speakers:
                raise ValueError(f"No speakers listed on row {line_number} in {path}")
            mapping[fields[0]] = speakers
    return mapping


def write_utt2speakers(path: Path, mapping: dict[str, set[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output:
        for utterance_id in sorted(mapping):
            speakers = sorted(set(mapping[utterance_id]))
            if not speakers:
                raise ValueError(f"No speakers found for {utterance_id}")
            output.write(f"{utterance_id} {','.join(speakers)}\n")


def parse_chime_time(value: str) -> float:
    value = str(value).strip()
    if ":" not in value:
        return float(value)
    parts = value.split(":")
    if len(parts) != 3:
        raise ValueError(f"Unexpected CHiME-6 time value: {value}")
    hours, minutes, seconds = parts
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def speech_like(words: str) -> bool:
    import re

    text = re.sub(r"\[[^\]]+\]", " ", words or "")
    text = re.sub(r"[^A-Za-z0-9]+", " ", text).strip()
    return bool(text)
