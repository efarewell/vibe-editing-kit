---
name: vibe-longform
description: Edit a multi-camera podcast (two or three speakers) into a finished long-form episode. Synced cameras, a precise transcript, speaker-led switching, a low-res proof the owner marks up with timecoded notes, a trailer open, name titles, then a timeline for Final Cut Pro, Premiere Pro or DaVinci Resolve, plus vertical clips for the reel skill. Use for "edit this podcast", "cut the episode", or timecoded notes on a proof.
---

# Long-form podcast editing

Part of the Vibe Editing Kit by Eric Farewell.

Turns a folder of podcast recordings (one file per camera, usually one mic per speaker) into:

- a **proof**: a small, low-resolution copy of the cut that the owner watches and marks up
- an **open**: a trailer of the best lines, the brand splash, the host's intro and a short sting
- **name titles** on each speaker's first sustained close-up
- a **timeline** of the same cut for the owner's editor, and a full-quality file when asked
- **shorts**: vertical clips of the best moments, handed to the reel skill

One tool does the work: `tools/longform.py`. Read `shared/SPINE.md` and your learnings file before anything else.

## The rule that shapes everything

The owner reviews every episode. Nothing goes to full quality until they have watched a proof and said yes. The proof is cheap, notes are cheap to apply, and only the parts that changed re-render. Notes use the timecodes of the proof they watched:

```
:11 black screen is too long
1:23 stay on the wide here
24:16 cut 5 seconds.
```

## How the editor thinks

1. **The speaker is the picture.** Whoever holds the floor is on screen.
2. **Stay through a monologue.** A short response or a burst of interjections never takes the shot from someone mid-thought. A switch needs a real handoff.
3. **Reactions must be big enough to read.** Cut to a listener only for a visible laugh, a smile or a spoken response, starting at its onset, then return to the speaker. Passive listening and handling a cup do not earn a cut. Never cut to someone adjusting a mic.
4. **The wide is for the room.** Open on it briefly so everyone is established. Use it for shared laughter and quick back-and-forth, and choose one handoff over several cuts in a few seconds.
5. **Keep the wide still.** Nobody drinking, adjusting a mic or settling while it is up. If no still moment exists nearby, stay tight.
6. **Vulnerable shares stay tight.** Put the wide before the share and pull in for the personal truth.
7. **No nervous cutting.** 2.5 seconds is the normal minimum shot.
8. **No clipped words.** Every cut snaps to silence. Dead air over 2.5 seconds tightens to about 1. Stalls, false starts, coughs and production talk come out, each splice covered by a camera change. Emotional pauses stay.
9. **Open on a hook.** Trim past housekeeping to the strongest line near the top, then build the full open (below).
10. **No burned-in captions on the full episode.** They belong on the shorts.

## Setup, every new session

1. `./setup.sh longform` once per machine.
2. `K="<kit>/longform/tools/longform.py"`, `EP="<episode folder>"`. Every command takes `--ep "$EP"` and, when a recording holds more than one conversation, `--section N`.
3. Every long command is resumable: on `MORE`, run it again until `DONE`.

## The process

**1. Probe.** `python3 "$K" probe --ep "$EP"` lists every camera and audio file and saves a frame from each camera in `_edit/frames/`. Look at the frames: which camera is the wide, and who sits in front of each close-up.

**2. Describe the episode.** Edit `_edit/episode.json`: set `master` to the wide (or the longest file), add `media_root` (the folder's real path on the owner's computer, if you are working through a mount), `spellings` for names the transcript gets wrong, and `sections`:

```json
"sections": [{"name": "Episode title", "start": 0, "end": null, "wide": "cam3",
  "speakers": {"Jordan": {"cam": "cam1", "mic": "mic1", "full_name": "Jordan Reyes"},
               "Sam":    {"cam": "cam2", "mic": "mic2", "full_name": "Sam Okafor"}}}]
```

- One mic file with a speaker on each channel: add `"channel": 0` (or 1) to that source and list it twice under two keys.
- No separate mics: use the camera as the mic (`"mic": "cam1"`).
- Two people on one mic: give both the same `mic`. The tool matches voices (step 6).
- Three speakers and two close-ups: leave `cam` out for the third; they get the wide.
- `full_name` is what the name title shows. The role comes from the brand pack's `titles`, or add `"title": "Guest"` here.
- `crop_x` (0 to 1) shifts a speaker's vertical crop for shorts. Lower moves them right in the frame.

**3. Brand.** `brand --dir <brand pack folder>`. It checks the pack and stops with a list if anything is missing.

**4. Sync and audio.** `sync`, then `audio`. Read `reference/audio.md` before trusting either. Sync confidence under 8, or drift over 40 ms per hour, means look at a clap or hard consonant in two cameras first.

**5. Look for people changes and stand-alone pieces.** `gaps --min 15` lists long silences with a wide frame before and after. Where the people changed, split `sections` there. Also look for pieces that are not the episode: a testimonial at the end, a recorded intro, a promo read. Give each its own section, tell the owner what you found and where, and ask what each should become. Never leave one inside the episode or drop it silently.

**6. Who is talking.** `turns`. With one mic each this is reliable. With a shared mic, look at a frame when each voice speaks, add `"voice_map": {"<mic>": ["Name for voice 0", "Name for voice 1"]}` to the section, and run `turns` again. For shared-mic recordings over 15 minutes use `tools/chunked_diarize.py`, which is resumable.

**7. Transcribe.** `transcribe` (about 20 minutes per hour of talk). Fix names through `spellings`.

**8. First cut.** `plan`, which prints screen time per camera. A guest-led interview should not be 70 percent host.

**9. Proof.** `proof` until `DONE`. Pull a handful of frames and check the angles before offering it. Tell the owner where it is and ask for notes.

**10. Apply notes.** `notes --text "..."` applies plain "cut N seconds" notes and prints the shots, words and silences around the rest. Then one small command per note; the table is in `reference/notes.md`. Re-proof: only touched parts re-render. Repeat until approved.

**11. The open and titles.** After the cut is approved, read `reference/open.md`. The trailer is an editorial decision, not a mechanical step: read the whole transcript, list candidates, choose six lines that build, and show the owner the list with a reason for each before you run anything. Then `trailer`, `open`, `titles`, and one more proof.

**12. Deliver.** `export` writes the timeline for Final Cut Pro, Premiere Pro and DaVinci Resolve (`--editor fcp|premiere|resolve|all`). Run `final` only when the owner asks for a rendered file, and tell them a long episode renders slowly without graphics acceleration.

**13. Shorts.** From `script`, choose moments that stand alone: one idea, a strong first line, a complete thought, 30 to 60 seconds. Show the list with times before cutting. `clip --from 12:40 --to 13:25` makes a vertical clip that stays on whoever is talking. Hand each to the reel skill for captions, title and end card.

**14. Audio episode.** If the owner publishes an audio podcast, pull the audio from their final export and master it: integrated -16 LUFS, true peak no higher than -1 dBFS, 44.1 kHz stereo MP3 at 192 kbps, with show art and ID3 tags. Measure the result before uploading. Stop on the host's review screen until the owner says publish.

**15. Learn.** Add every ruling from the session to the learnings file.

## What this version does not do

- B-roll. It is out of version one.
- Reordering the conversation itself. The trailer borrows lines; the episode stays in recorded order.
- Naming voices on a shared mic without a look at the picture.
- Listening. Every audio judgment comes from levels, silence maps and transcripts. Say so when you report a repair.

## Requirements

ffmpeg, Python 3.10+, `numpy`, `pillow`, `sherpa-onnx`. Models are fetched by `setup.sh`. No API keys.
