---
name: vibe-reel
description: Turn one talking-head video, or one moment cut from a podcast, into a finished vertical reel edited for watch-through, with exact captions, a name title, the logo and an end card. Use for "make a reel", "cut a short", "caption this clip", or notes on a delivered short.
---

# Short-form reels

Part of the Vibe Editing Kit by Eric Farewell.

Turns one vertical talking-head clip into a finished reel for Instagram, Facebook, TikTok and YouTube Shorts: the speaker the whole way, captions that match every word, a name title and logo once the opening line has landed, and a short end card.

The work is done by `tools/reel.py` and `shared/tools/word_times.py`. Read `shared/SPINE.md` and your learnings file before anything else.

## How the editor thinks

1. **Connection first.** Viewers stay for the speaker's eyes and what's true. The opening seconds are the face and the story, with nothing laid over them.
2. **A complete thought, always.** A short ends on a finished sentence, even if that means pulling more footage from the master recording. If it can't stand alone, take it out of the batch. Do not rescue it with a smaller edit.
3. **Hook in the first second.** Open on the tension line. Cut "Hi, my name is."
4. **Captions carry the voice.** Two or three words, all caps, the spoken word lit in the accent color, matching exactly what was said, never ending a line on a small word.
5. **One steady camera.** No punch-in on every sentence. It reads as jumpy.
6. **Clean cuts, room to breathe.** Every cut lands after the voice has died away. Pauses tighten to about a quarter second. Emotional stories run about a minute: flow over punch.
7. **Name the speaker.** A lower third and the logo, drawn from the brand pack.
8. **Swearing stays by default,** since captions match spoken words. When a word must go, mute it and star the caption. Do not cut it out of the timeline.
9. **No b-roll and no music** in version one, unless the owner supplies music and asks.
10. **Truth.** On-screen text comes from what was said.

## The process

**1. Intake.** Copy the clip into a working folder. Never edit the original. Note length and orientation.

**2. Time the words.** One command listens to the clip and writes the words file:

    python3 <kit>/shared/tools/word_times.py --video clip.mp4 --out words.json

If you have a verbatim transcript (for example the master transcript of the podcast the clip came from), pass `--transcript`. Your text is kept and each word takes its time from the audio. Then read the sentences:

    python3 <kit>/reel/tools/reel.py words --words words.json

Read them against what the speaker says. Fix names and brand spellings in `words.json` before going on.

**3. Choose the cut.** Hook, problem, the human beat, turn, how it works, emotional truth, invitation. Drop asides and repeats first. Up to about 60 seconds for emotional stories.

**4. Write the recipe.** Copy `example/recipe.json`. Set `keep_sentences` to the sentence numbers you are keeping (or `"all"`), and the speaker's name under `title`. Then set the cut points from the word times:

    python3 <kit>/shared/tools/word_times.py --video clip.mp4 --out words.json --recipe recipe.json

That writes `spans`: each kept stretch starts in the silence before its first word and ends after its last word has died away.

**5. Render.** `python3 <kit>/reel/tools/reel.py render --recipe recipe.json`. It checks the brand pack first and stops with a list if anything is missing.

**6. Watch it like a viewer.** Pull frames at the first second, each cut, the title and the end card. Then:

- Transcribe the finished file (`shared/tools/transcribe_clips.py`) and read it against the intended words. The first and last sentences must be whole, with no stray fragment of the next word.
- Read the build record beside the file (`.build.json`): picture and sound should end within one frame of each other.
- Check that no caption is missing a word the speaker says.

**7. Deliver** with a few plain lines on what changed, and one next step at most.

**8. Learn.** Add every ruling to the learnings file.

## Shorts from a podcast

- Cut as many shorts as the episode supports, quality over count, and only from the episode the owner names. Show the list with times before rendering.
- Pull each clip with the long-form tool (`clip --from --to`), once per speaker (`--speaker`) when the short has a handoff, so the last word lands on the right face.
- Before extending a short, check the neighboring shorts so two don't share the same lines.
- When captions are off, rebuild the words from the clip's own audio with `word_times.py`. Do not nudge offsets by hand.
- The owner's notes come as times in the finished short. Pauses were squeezed out, so finished time is not source time. Walk the kept spans to convert, then confirm the spot against the audio.

See `reference/captions.md` for the cut-point rules, the recipe fields and the quality checkpoint.

## After approval

When a batch is approved, write a title and description for each platform in the brand's established voice (read the account's existing posts first and match them), and prepare the schedule at the account's proven best time. Scheduling and posting need the owner's yes. Record which file is behind which post, so a later fix can be swapped in before it publishes.

## Requirements

ffmpeg with libass, Python 3.10+, `pillow`, `numpy`, `sherpa-onnx`. The Parakeet model is fetched by `setup.sh`. No API keys.
