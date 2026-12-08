# CHiME-6

The kit does not include CHiME-6 audio or transcripts.

```bash
./local/download_chime6.sh --data "${DATA_ROOT}"
./local/prepare_chime6.sh --data "${DATA_ROOT}"
```

Raw files go under `${DATA_ROOT}/chime6/raw_data`; prepared manifests,
segments, metadata, and trials go under `${DATA_ROOT}/chime6/prepared`.

Core scenarios: `chime6_domestic_farfield` and `chime6_overlap`.

`utt2spk` keeps one primary speaker per utterance for compatibility with
standard Kaldi-style tooling. The preparation also writes `utt2speakers`, a
comma-separated speaker set. Wearable segments contain their primary speaker;
array segments contain every annotated speaker with positive-duration overlap.
The canonical trial labels use this set: if the enrollment speaker is present
in the test segment, the pair is `target`. Audio, segment boundaries, pair
identities, and row order are unchanged by this labeling rule.

The exact trial fingerprints are recorded in
`resources/core_trial_fingerprints.tsv`; run
`python3 tools/verify_core_trials.py --data "${DATA_ROOT}"` after preparation.

Follow the upstream CHiME-6 terms.
