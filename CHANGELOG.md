# Changelog

## 0.3.0 - 2026-12-08

- Add deterministic `utt2speakers` sidecars for CHiME-6 and AliMeeting.
- Define overlap-aware labels by speaker presence in the test segment: any
  positive-duration presence of the enrollment speaker makes the trial a
  `target`.
- Preserve scalar `utt2spk` as the primary-speaker compatibility field and
  keep audio, segment boundaries, pair identities, and row order unchanged.
- Relabel the four affected core trial sets and freeze their new fingerprints.
- Add speaker-set columns to CHiME-6 and AliMeeting pair metadata.

## 0.2.2 - 2026-10-27

- Commit the historical 10,000-utterance GSC manifest and matching
  `24c93fc5...` trial file as the sole canonical `gsc_short` protocol.
- Make canonical GSC preparation validate the official archive, testing list,
  manifest, source paths, and frozen trial fingerprint before writing metadata.
- Keep the previous random GSC subset/trial generator behind the explicit
  `--legacy-random true` opt-in.

## 0.2.1 - 2026-10-18

- Freeze the VoxCeleb Short and CN-Celeb Short crop source IDs, sample offsets,
  lengths, sample rates, and decoded PCM SHA-256 fingerprints.
- Verify all canonical short audio before precheck, scoring, or embedding-cache
  reuse.
- Invalidate only stale short-utterance entries in legacy embedding caches.
