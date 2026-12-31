---
name: vibe-testimonial
description: Build an uplifting retreat or event video from a footage folder. Sit-down testimonials cut into a story, b-roll of the experience, music, captions and a brand end card, delivered long and short, horizontal and vertical, with an extended cut on request. Use for "make the retreat video", "cut the testimonials", or notes on a delivered cut. Needs sit-down interviews; it is not for travel videos without them.
---

# Retreat and event testimonial videos

Part of Vibe Video by Eric Farewell.

Builds a testimonial video from a folder of mixed footage: interviews cut into a story, full-screen footage of the experience, music, captions and the brand end card. Delivers a long form (about 2 to 2.5 minutes) and a short form (about 45 to 50 seconds), each in 16:9 and 9:16, and on request an extended cut of 4 to 5 minutes.

Read `shared/SPINE.md`, your learnings file to its last line, and the project's notes file before anything else. Write each note the owner gives into that notes file as it arrives, and check each one in the finished video before anything goes back.

## The method

Make every version, at every length, this way.

1. **Read every minute of the interviews before choosing anything.** List each clean, whole sentence with an emotional or concrete payload, speaker by speaker. The best lines are often outside the obvious answers.
2. **Build in acts.** Why they came, what the experience did, the people, what makes this different, the invitation. Each act opens on its strongest line and ends on one that lands.
3. **Whole sentences only.** Join pieces only at a full stop, with a breath of the speaker's own room tone between them. A splice inside a sentence reads as a correction even when it is covered and pace-matched. If a line can't be made clean, use a different line.
4. **Let people talk.** Vulnerable and concrete lines stay on the speaker's face. Footage illustrates the words, hides an internal cut or bridges a handoff, then gets out.
5. **Let the viewer get to know them.** Key speakers come back across the arc.
6. **Music breathes between acts.** A 4 to 5 second montage of the best moving footage after an emotional peak.
7. **Clean handoffs.** Each new speaker is already talking when the cut arrives. The same speaker twice in a row starts on footage.
8. **The most important line stays on the speaker's face.** Footage covers the lead-in and gets out before it.
9. **Then every check in step 9,** including a transcript of the finished voice track.

Length is whatever the material can carry. The shorter versions are condensations made by the same rules, not a different method.

## The editor's principles

1. **Every share sounds natural.** Cut stumbles, false starts, fillers, stutters, throat clears and other voices. Tighten hesitations to a breath. Never clip a word. Start on the first real word.
2. **Faces only when you can hear them.** A face on screen is either speaking in sync or silent in the source. Cut to a new speaker within about a tenth of a second of his first word, never while he waits.
3. **Footage fits the line.** Watch every clip through its whole window, to its last frame. Nothing that contradicts or undercuts the words above it.
4. **Never repeat. One moment, one shot.** Not the same clip, not the same scene, not two takes of one moment. Give every piece of footage the clock time it shows (a photo's capture time, or a clip's start plus its in-point) and never use two within about 75 seconds of each other: a burst, a Live Photo and the clip shot alongside it are one moment. Different moments that look alike count too. At most two shots of any one kind, never side by side. Consecutive file numbers are usually the same scene.
5. **Short holds under speech.** One clip per short cutaway, and none much over 3 seconds while someone talks. Montage breaks are the exception.
6. **Steady, sharp and smooth as shot.** Replace a shaky, soft or low-frame-rate clip. Do not fix it.
7. **One camera, vivid.** Grade phone and main-camera footage toward each other, on the whole frame. Never relight or cut out a person. Sharpen only footage that is upscaled past about 1.3 times.
8. **Verticals are their own edits.** Vertical-native footage and a story built for the format, never a crop of the horizontal. Anything shown in the other shape is cropped on the face or the action, chosen by looking at the whole frame with the crop drawn on it, never left at the frame's centre. A group photo keeps everyone in it.
9. **Sound.** Voices first. Music under, ducked by voices. A scene's own sound, subtly, when it carries life. -14 LUFS, true peak -1.5.
10. **Open and close on the group.** A slow fade up from black onto an establishing shot, never a selfie. Close on a still group photo under the end card, with a very slow push and the call to action.
11. **People on screen have names.** Each speaker gets a name and where they're from. Ask the owner for any you don't know. Hosts don't introduce themselves on camera; the title does it.
12. **Moving footage of people beats a still.** A static photo that doesn't carry anyone's energy gets cut. When only stills are left, stay on the speaker's face.

`reference/footage-qc.md` and `reference/speech-cleaning.md` hold the detail behind these.

## Event promos

A promo for an event that is still to come is a different job from a recap. It is built to make someone want to be in the room.

- **The hosts lead, and the testimonials answer them.** A host makes a claim, and someone who was there answers it with what happened to them. Braid the testimonials between the hosts' sentences. Close on a quick chorus of short lines, then the invitation.
- **Open on a host's face, already talking.** The first word lands within about a tenth of a second of the first frame. Measure the voice on the waveform; a recognizer's word start runs early.
- **Desire and some mystery.** Show the whole experience, not one exercise. Honor what was promised private: never show what happens inside a private moment, use no sound from it, and show no one in their rawest moment. Show the work and the people around it instead. Check the title background too.
- **Cut out of a speaker on their last word.** Never hold a face through the pause after it.
- **A host's jump cut keeps its size.** Across removed lines, keep the same zoom, shift the crop so the face lands in the same place, and use a short dissolve of about nine frames.
- **Lines fed to a speaker are not theirs.** In a pickup session someone may say a line quietly for the speaker to repeat. Use only the speaker's own take, or the lips won't match.
- **Phone testimonials get cleaned and matched.** Measure each piece's noise floor, clean the voice, and punch a wide-lens phone shot in to waist-up so it sits with the studio footage.
- **Music is a real track the owner picks,** never synthesized. For a promo it starts quiet and grows. Offer a few to choose from, and write down the exact settings of the mix they approve so a revision doesn't drift.
- **Both shapes.** In the horizontal, a vertical source sits whole over a soft blurred fill of itself. Never three of those in a row.
- About two minutes. Under three if it is going to Instagram.

The tools in this version build recap videos from sit-down interviews. The promo method above is done with the same engine and your own plan; a ready-made promo plan is not included.

## Tools

All in `tools/`. Settings come from the environment: `WORK` (folder with the interview wav, words, qc.json, srcmeta.json, live_set.json), `KIT_DIR` (this kit), `BRAND` (your brand pack), `PROJECT` (names the output files), `TESTIMONIALS` (interview file name), `MUSIC` (default `_edit/audio/music.wav`), `REELS` (names of long compilation reels, comma separated).

| Tool | What it does |
| --- | --- |
| `qc.py`, `qc_reel.py`, `surfscan.py` | Score every clip for frame rate, focus, shake and exposure, with thumbnails. Resumable |
| `transcribe.py` | Word-timed transcript of the interview |
| `audio_probe.py`, `asr_check.py` | Energy maps and speech-model checks for every cut point |
| `edl_engine.py` | Turns your plan into edit lists and enforces the rules |
| `edl_plan_example.py` | A small invented plan showing the shape. Copy it and replace every line |
| `lint_edl.py`, `check_silent_talking.py` | Rule checks that must pass before rendering |
| `render_all.py`, `build.py` | Render shots (cached by content), captions, end card, audio, mux |

## The process

**1. Intake.** Ask only what the folder can't answer: lengths, shapes, music. The owner supplies the music track. Note which file is the interview, which are compilation reels, which `.MOV` files are Live Photos (a matching `.HEIC` or `.JPG`, about 3 seconds), and which are slow motion. Probe every file into `srcmeta.json` (display width and height after rotation, HDR flag, duration).

**2. Check the brand pack.** `python3 <kit>/shared/tools/brand.py check <brand pack> --for testimonial`.

**3. Score the footage.** Copy `qc.py` and `qc_reel.py` into `<project>/_edit/qc/` and run them until done. Make labeled contact sheets and look at them. Numbers find candidates; your eyes decide.

**4. Transcribe and choose the shares.** Read the whole transcript. Choose the lines for the arc.

**5. Clean every share.** This is the part the owner hears. Follow `reference/speech-cleaning.md` for each piece edge.

**6. Write the plan.** Copy `edl_plan_example.py` to your work folder as `edl.py`: the voice pieces, the footage library, then each cut. `python3 edl.py` writes `edl_<cut>.json`.

**7. Check before rendering.** `lint_edl.py <edl> h` and `v`, and `check_silent_talking.py <edl> h`. Both must come back clean.

**8. Render.** Copy `render_all.py` and `build.py` to the project root. Every step is resumable:

- `python3 build.py shots long h _r1 150` until all shots are cached
- `python3 build.py finish long h _r1`
- `python3 build.py audio long`
- `python3 build.py mux long h`

**9. Watch it like a viewer.** Every check passes before the owner sees it:

- A contact sheet with one frame per shot, labeled with its time. Look at every frame: fits the line, in focus, no empty frame, no repeat.
- Exposure at every footage-to-footage cut.
- Transcribe the final voice track and read it against the intended text: no stumble, no stutter, no clipped word.
- `check_silent_talking.py` clean.
- Loudness of the whole file and of each montage break.
- End card frame: logo centered, call to action clear of any face.
- The first frame: the first speaker is talking within about a tenth of a second.
- One frame per footage shot, side by side: no two from the same moment, no look-alikes.
- Every crop: faces and action in frame, in both shapes.
- The notes file: every note checked in this render.

**10. Deliver** the long horizontal first, with a short list of what changed mapped to the owner's notes. After their yes, carry every fix to the vertical and the short form, re-run the checks, and deliver those.

**11. Learn.** Add each new ruling to the learnings file.

## Requirements

ffmpeg, Python 3.10+, `numpy`, `soundfile`, `sherpa-onnx`, `opencv-python`, `pillow`, `pillow-heif`. The Parakeet model is fetched by `setup.sh`.
