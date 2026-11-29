# Audio: sync, drift, gating and bleed

Most of the hard problems in a multi-mic podcast are audio problems, and most of them sound like "echo." Work through this list in order before you believe any other explanation.

## 1. Check sync across the whole recording

`sync` estimates an offset and a drift for every source against the master. Do not trust it from the start of the file alone.

- Cross-correlate each mic and each camera's own audio against one reference in 6 to 8 second windows, every few minutes, from start to finish. A straight line through those points is drift.
- **Mics on one recorder share one clock.** If `sync` gives drift to one track of a multitrack recorder and zero to the others, it is wrong about the others. Give every track from the same device the same drift and refit its offset. Identical file sizes are the tell.
- An error of two frames between mics is audible as echo and visible as lip sync that slips late in the episode.

## 2. Drift is corrected continuously

The mix is built in chunks. A mic with drift is re-timed inside each chunk by a plain resample (`asetrate` then `aresample`), so it stays on master time at every instant, not only at chunk starts. A pitch-preserving tempo filter does not align cleanly at ratios this small.

## 3. Gating and ducking

Every mic in a flat mix stays open while other people talk, and each one picks up the room a beat late. The tool lowers each mic in two layers:

- **Turn gate.** A mic drops to a low floor when its owner has no turn activity, with a soft attack and release so word onsets survive.
- **Level duck.** A mic that is more than 6 dB quieter than the loudest other mic is lowered further, up to 24 dB. This catches the case the turn gate cannot: one person sustaining a loud delivery while others interject quietly. The loudest mic is never reduced, so nobody's own words are suppressed.

The gate needs `turns`. On a fresh episode run `audio`, `turns`, then `audio --force` to build the gated mix.

## 4. Bleed fools the transcript

Each mic is transcribed alone. A loud voice leaking into a neighbor's mic gets credited to that neighbor, and the transcript shows two people saying the same words a beat apart. It reads like call and response. It is one voice.

- Check per-mic levels before believing an overlap. Real speech reaches that person's normal level; bleed sits 10 dB or more below it.
- Bleed also breaks one long turn into a cluster of short ones, which can trip a camera cut mid-monologue.
- Decide who holds the floor from levels (a mic over its speech level and 6 dB over every other, for 3 seconds or more), not from transcript labels.

## 5. On-camera mics with no lavs

Each close-up camera's mic hears everyone at similar volume. If the transcript shows near-identical text under two names at the same times, point both speakers at the same mic and use the shared-mic voice-matching path, even though each person has a camera.

## 6. Verify the right thing

- **A clean build is not proof.** Compare audio extracted from the delivered proof against the previous proof at the flagged timestamp. If the two extracts are identical, nothing changed, however good the fix looked in isolation.
- **Caches go stale.** The mix is cached by the gate envelopes' content. A change to how the mix is built that does not change the envelopes reuses old chunks. Move the `mixchunks_*` folder and `mix.wav` aside before rebuilding after any such change.
- **A wide loudness window hides the effect.** One loud burst dominates an average. Scan in steps of a second or less to find a stretch where one speaker truly dominates, and measure there.
- **Level statistics do not settle "this mic runs hot."** Ask for a timestamp and look at that moment.
- **Read sample formats correctly.** Treating 24-bit audio as 16-bit gives near-zero correlation everywhere and looks like a disproved theory.

## 7. Coughs and throat clears

Speech models drop them, so the transcript will not show them. Sweep each mic for loud bursts no transcribed word covers, confirm on camera, and remember laughter often scores as a cough. Duck the cough on its own mic, keep the other voices, and cover the splice with the wide or an engaged listener.

## 8. Recorded intros

The first take of an intro recorded at the end of a session is often a false start. Find the clean take from per-mic level gaps and confirm by transcribing it. Match its loudness to the episode with integrated loudness (LUFS), not RMS against a quiet stretch.

## 9. Frame grid

Every time in the cut is snapped to the frame grid before rendering. Unsnapped shot lengths make picture and sound round differently and drift apart by a few frames inside long spans.
