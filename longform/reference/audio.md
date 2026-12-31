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

The owner should never have to flag one. Find them before the first proof, on every episode.

Speech models leave them out, so the transcript will not show them and a word-based pass misses nearly all. Find them by sound, on each person's own mic:

1. List every stretch of the cut where that mic is loud and no transcribed word from its owner sits under it.
2. Look at each as a spectrogram, large. `ffmpeg -ss <start> -t 6 -i _edit/audio/<mic>.wav -lavfi showspectrumpic=s=1200x400:legend=0 sheet.png` draws one.
   - A throat clear is a row of three to six sharp vertical stripes at full height, or a smooth full-height block of noise a quarter of a second long.
   - A cough is a very loud burst, a rough "ahem", or a run of breathy bursts under the other person.
   - "Mm-hmm" is neat horizontal lines in one or two blobs. A laugh is evenly repeated blobs. Leave those.
   - If a listener's sound is not clearly a word, an "mm-hmm" or a laugh everyone shares, treat it as a cough.
3. Confirm on camera, then fix every one:
   - **In the speaker's own pause:** cut the whole pause and cover the splice with about three seconds of the wide, or with the listener's close-up when they are giving a big reaction right then. If the person coughing would be seen coughing on the wide, use a close-up of someone else.
   - **On a listener's mic while someone else talks:** that mic needs to come down over the cough. This version has no command for it, so mark the time for the owner to lower in their editor, or cut the moment when the talk allows.
   - **A listener's cough during the speaker's pause** bleeds into the speaker's mic too. Lowering one mic is not enough: cut the pause.
   - **When a cough ends an answer,** bring the next speaker in earlier.
4. Check the sound and the picture of the finished proof at each fix.

Visible or audible laughter right where a cut lands is a different problem. A cover shot does not fix it, because the sound is still there. Cut the whole span and land on the person composed.

## 8. Recorded intros

The first take of an intro recorded at the end of a session is often a false start. Find the clean take from per-mic level gaps and confirm by transcribing it. Match its loudness to the episode with integrated loudness (LUFS), not RMS against a quiet stretch.

## 9. Frame grid

Every time in the cut is snapped to the frame grid before rendering. Unsnapped shot lengths make picture and sound round differently and drift apart by a few frames inside long spans.

## 10. Hum

A bad ground puts a steady buzz at the mains frequency and its multiples under one mic for a whole recording. Before the first proof, look at a spectrogram of a quiet stretch of every mic: hum is a stack of thin, perfectly horizontal lines that never moves. More than about 10 dB above the room is audible. Clean the original recording, then rebuild the mix. After cleaning, compare every half second with the raw mic: the cleaned file must never have more buzz than the original. A remover that judges by the loudness of the whole moment can mistake a quiet "s" for hum and spray buzz back into speech.

## 11. Short responses and ghosts

The gate holds a mic down while its owner is quiet, so a short "mm-hmm" or "yeah" can be heard only faintly, through the other person's mic. It sounds sloppy. Find every short voiced response and make sure that person's own mic is up for it.

For the same reason, never silence a real word or response on one mic alone. It stays as a ghost in the other mic. Keep it, with its own mic up, or cut the moment.

## 12. The end

An episode never ends on a breath in, a cough, or the start of the next word. Check every mic after the last word: let the last response or laugh finish, leave about a second of air, and cut before anything else starts. No fade.

## 13. The finished mix runs behind the mic files

The mix can sit a few hundredths of a second later than the per-mic files, and the gap grows through a long recording (about an eighth of a second after an hour in one case). A cut point measured on a mic file and applied to the mix lets a sliver of the next word through. Measure the gap between the mic files and the finished mix first, and convert every time before cutting. Then check the join in the finished file.

