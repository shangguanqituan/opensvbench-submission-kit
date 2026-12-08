# AliMeeting

The kit does not include AliMeeting audio or annotations.

```bash
./local/download_alimeeting.sh --data "${DATA_ROOT}"
./local/prepare_alimeeting.sh --data "${DATA_ROOT}"
```

Raw files go under `${DATA_ROOT}/alimeeting/raw_data`; prepared segments,
manifests, metadata, and trials go under `${DATA_ROOT}/alimeeting/prepared`.

Core scenarios: `alimeeting_near_far` and `alimeeting_overlap`.

`utt2spk` remains the primary-speaker compatibility field. The preparation also
writes `utt2speakers`, a comma-separated speaker set: near-field segments keep
their primary speaker, while far-field segments include every annotated speaker
whose interval intersects the segment for a positive duration. A trial is
`target` whenever the enrollment speaker appears in the test segment's set.
Audio, segment boundaries, pair identities, and row order are unchanged.

The exact trial fingerprints are recorded in
`resources/core_trial_fingerprints.tsv`; run
`python3 tools/verify_core_trials.py --data "${DATA_ROOT}"` after preparation.

Follow the upstream AliMeeting terms.
