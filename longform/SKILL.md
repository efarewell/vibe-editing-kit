---
name: vibe-longform
description: Edit a multi-camera podcast (two or three speakers) into a finished episode, or split a long question-and-answer recording into several standalone episodes. Synced cameras, a precise transcript, speaker-led switching, a gate the cut must pass, a low-res proof the owner marks up with timecoded notes, a trailer open, name titles, then a timeline for Final Cut Pro, Premiere Pro or DaVinci Resolve, plus vertical clips for the reel skill. Use for "edit this podcast", "cut the episode", "split this into episodes", or timecoded notes on a proof.
---

# Long-form podcast editing

Part of Vibe Video by Eric Farewell.

Turns a folder of podcast recordings (one file per camera, usually one mic per speaker) into:

- a **proof**: a small, low-resolution copy of the cut that the owner watches and marks up
- an **open**: a trailer that tells one short story from the episode, the brand splash, the host's intro and a short sting
- **name titles** on each speaker's first sustained close-up
- a **timeline** of the same cut for the owner's editor, and a full-quality file when asked
- **shorts**: vertical clips of the best moments, handed to the reel skill

One recording that works through several questions can also become several standalone episodes of 5 to 18 minutes. See `reference/midlength.md`.

One tool does the work: `tools/longform.py`. Two more check it: `tools/audit_edit.py` and `tools/check_episode.py`. Read `shared/SPINE.md`, your learnings file to its last line, and the recording's notes file before anything else.

## The rules that shape everything

**The owner reviews every episode.** Nothing goes to full quality until they have watched a proof and said yes. The proof is cheap, notes are cheap to apply, and only the parts that changed re-render. Notes use the timecodes of the proof they watched:

```
:11 black screen is too long
1:23 stay on the wide here
24:16 cut 5 seconds.
```

**The first proof they see should be the last.** No proof goes to the owner until `check_episode.py` prints READY. Write every note into the recording's `_edit/NOTES.md` as it arrives, and check each one in the rendered file before sending anything back. A note on one episode is a note on all of them.

## How the editor thinks

1. **The speaker is the picture.** Whoever holds the floor is on screen. When someone answers back or laughs big inside another person's story, go to them from their first word through the laugh, then back.
2. **Stay through a monologue.** A short response or a burst of interjections never takes the shot from someone mid-thought. A switch needs a real handoff.
3. **Reactions must be big enough to read.** Cut to a listener only for a visible laugh, a smile or a spoken response, starting at its first sound, then return to the speaker. Passive listening and handling a cup do not earn a cut. Never force a reaction. Never cut to someone adjusting a mic.
4. **The wide is for the room.** Open on it briefly so everyone is established. Use it for shared laughter and quick back-and-forth, and choose one handoff over several cuts in a few seconds.
5. **Keep the wide still.** Nobody drinking, adjusting a mic, on a phone or settling while it is up. If no still moment exists nearby, stay tight.
6. **Vulnerable shares stay tight.** Put the wide before the share and pull in for the personal truth. This beats every other camera rule: never cut away from a vulnerable share to add variety or to hide a splice.
7. **No nervous cutting.** 2.5 seconds is the normal minimum shot, and nothing under half a second ever. A jump on the same camera gets covered unless the person barely moves; then let it stand rather than cut away mid-thought.
8. **No clipped words.** Every cut snaps to silence. Dead air over 2.5 seconds tightens to about 1. Stalls, false starts, coughs, throat clears and production talk come out, each splice covered by a camera change. Emotional pauses stay.
9. **Nothing of one person in another's close-up.** A knee, hand or foot swinging into frame gets cropped out or covered by the wide.
10. **Open on a person, not an idea.** Trim past housekeeping to the strongest line near the top: a real question with a stake, or someone in trouble. Then build the full open (below).
11. **The end sounds like an end.** Close on the last speaker or a calm wide with about a second of air. Let a closing laugh finish. No fade, no breath in, nothing starting.
12. **No burned-in captions on the full episode.** They belong on the shorts.

## Setup, every new session

1. `./setup.sh longform` once per machine.
2. `K="<kit>/longform/tools/longform.py"`, `EP="<episode folder>"`. Every command takes `--ep "$EP"` and, when a recording holds more than one conversation, `--section N`.
3. Every long command is resumable: on `MORE`, run it again until `DONE`.
4. Copy `shared/NOTES-template.md` to `$EP/_edit/NOTES.md` if it isn't there yet.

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
- Give a new section a number that has never been used on this recording. A reused number mixes old state into the new cut.

**3. Brand.** `brand --dir <brand pack folder>`. It checks the pack and stops with a list if anything is missing.

**4. Sync and audio.** `sync`, then `audio`. Read `reference/audio.md` before trusting either. Sync confidence under 8, or drift over 40 ms per hour, means look at a clap or hard consonant in two cameras first.

**5. Look for people changes and stand-alone pieces.** `gaps --min 15` lists long silences with a wide frame before and after. Where the people changed, split `sections` there. Also look for pieces that are not the episode: a testimonial at the end, a recorded intro, a promo read. Give each its own section, tell the owner what you found and where, and ask what each should become. Never leave one inside the episode or drop it silently.

**6. Who is talking.** `turns`. With one mic each this is reliable. With a shared mic, look at a frame when each voice speaks, add `"voice_map": {"<mic>": ["Name for voice 0", "Name for voice 1"]}` to the section, and run `turns` again. For shared-mic recordings over 15 minutes use `tools/chunked_diarize.py`, which is resumable.

**7. Transcribe.** `transcribe` (about 20 minutes per hour of talk). Fix names through `spellings`.

**8. First cut.** `plan`, which prints screen time per camera. A guest-led interview should not be 70 percent host. Then `python3 <kit>/longform/tools/audit_edit.py --ep "$EP"`: it cuts the fillers the transcript caught, gives back cutaways that show a listener saying nothing, deletes camera flicker and covers jumps on the same camera. Run it again after any batch of edits.

**9. Before the first proof: sound and picture.** The owner should never have to flag a cough.

- **Coughs and throat clears, by sound.** Transcripts leave them out. Follow section 7 of `reference/audio.md` on every mic and fix each one.
- **Hum.** Check every mic for a steady buzz (section 10).
- **Responses.** A short "mm-hmm" that the gate is holding down is heard only as a ghost through the other mic (section 11).
- **Hands and frame.** Pull frames from every wide and the first 40 seconds of close-ups and look at the hands, zoomed in on each person: no phones, no fidgeting, no drinking, and nothing of one person in another's close-up.
- **Production talk.** Time checks, "are we recording", "edit this out" and anything the hosts say to the editor come out, wherever they are. When a host says on the recording to cut a section, cut from that line to where the next topic starts.

**10. The gate, then the proof.** `python3 <kit>/longform/tools/check_episode.py --ep "$EP"`. Fix every line marked `x`, look at every line marked `?`, and write what you looked at in `_edit/qc/looked_s<N>.json` as the tool asks. When it prints READY: `proof` until `DONE`. Check the proof by more than its length: pull frames from late in the file. Tell the owner where it is and ask for notes.

**11. Apply notes.** Write each one into `_edit/NOTES.md` first. `notes --text "..."` applies plain "cut N seconds" notes and prints the shots, words and silences around the rest. Then one small command per note; the table is in `reference/notes.md`. Run the gate again, then re-proof: only touched parts re-render. Before sending it back, go down the whole notes file in the rendered proof.

**12. The open and titles.** After the cut is approved, read `reference/open.md`. The trailer is an editorial decision, not a mechanical step: write the story in one sentence, read the whole transcript, choose whole thoughts that tell that story in order, and show the owner the script with a reason for each line before you run anything. Then `trailer`, `open`, `titles`, the gate, and one more proof.

**13. Deliver.** `export` writes the timeline for Final Cut Pro, Premiere Pro and DaVinci Resolve (`--editor fcp|premiere|resolve|all`). Run `final` only when the owner asks for a rendered file, and tell them a long episode renders slowly without graphics acceleration.

**14. Shorts.** From `script`, choose the moments most worth sharing: one finished story each, with trouble, a turn and a payoff, usually 45 to 90 seconds. Fewer and better. `clip --from 12:40 --to 13:25` makes a vertical clip that stays on whoever is talking. Hand each to the reel skill for captions and end card, and through its gate. Carry every fix made in the episode to the shorts cut from the same footage.

**15. Publish.** When the owner has exported the final and said it's done, move to the publish skill (`publish/SKILL.md`): the audio podcast episode, the video upload with chapters and captions, and the shorts on a schedule. Nothing goes out without the owner's yes.

**16. Learn.** Add every ruling from the session to the learnings file. If it changes a rule on the rules page, change that line. If a tool could have caught the mistake, teach the tool.

## What this version does not do

- B-roll. It is still out.
- Reordering the conversation itself. The trailer borrows lines; the episode stays in recorded order.
- Naming voices on a shared mic without a look at the picture.
- Listening. Every audio judgment comes from levels, silence maps, spectrograms and transcripts. Say so when you report a repair.
- Muting one mic over a cough, removing hum, a persistent logo watermark and an end screen with a question. The method for each is written down in the references; the tools for them are not in this version.

## Requirements

ffmpeg, Python 3.10+, `numpy`, `pillow`, `sherpa-onnx`. Models are fetched by `setup.sh`. No API keys.
