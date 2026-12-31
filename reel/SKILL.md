---
name: vibe-reel
description: Turn one talking-head video, or one moment cut from a podcast, into a finished vertical reel edited for watch-through, with exact captions, a name title, the logo and an end card, checked by a gate before the owner sees it. Use for "make a reel", "cut a short", "caption this clip", or notes on a delivered short.
---

# Short-form reels

Part of Vibe Video by Eric Farewell.

Turns one vertical talking-head clip into a finished reel for Instagram, Facebook, TikTok and YouTube Shorts: the speaker the whole way, captions that match every word, a name title and logo once the opening line has landed, and a short end card.

The work is done by `tools/reel.py` and `shared/tools/word_times.py`, and checked by `tools/check_short.py`. Read `shared/SPINE.md`, your learnings file to its last line, and the recording's notes file before anything else.

## How the editor thinks

1. **Connection first.** Viewers stay for the speaker's eyes and what's true. The opening seconds are the face and the story, with nothing laid over them. No headline on screen: the first line is the hook.
2. **One finished story.** Trouble, a turn, a payoff. Write the story in one sentence before cutting. If a clip can't stand alone, take it out of the batch. Do not rescue it with a smaller edit.
3. **Open on a person in trouble or a real question with a stake,** never on an idea. If the only opening is a principle, look later in the answer for a scene line, or drop the clip. Cut "Hi, my name is."
4. **Whole thoughts.** Never start mid-sentence and never stop before the thought is finished, even if that means pulling more footage from the master recording. Read what is said right before the first line and right after the last one. Keep the "And", "But" or "So" that opens the phrase, with its caption. Longer and clear beats shorter and confusing.
5. **The end looks like an end.** The last sound is the last word of a finished thought. No next word starting, no breath in, and the speaker must not look like they are about to keep talking. The end card never starts while they are still talking.
6. **Cut side remarks that don't serve the story,** even a good joke. Leave out a line that sounds harsh or boastful without its context. Never arrange someone's words so they mean something that person didn't.
7. **Captions carry the voice.** Two or three words, all caps, the spoken word lit in the accent color, matching exactly what was said, never ending a line on a small word.
8. **One steady camera.** No punch-in on every sentence. It reads as jumpy. Same clothes all the way through when a short joins two moments.
9. **Clean cuts, room to breathe.** Every cut lands after the voice has died away. On a single talking-head take, pauses tighten to about a quarter second. On podcast footage keep them near a second, or the natural pauses turn into jump cuts.
10. **Name the speaker.** A lower third and the logo, drawn from the brand pack.
11. **Swearing stays by default,** since captions match spoken words. When a word must go, mute it and star the caption. Do not cut it out of the timeline.
12. **No b-roll and no music,** unless the owner supplies music and asks.
13. **Truth.** On-screen text comes from what was said.

## How long

It depends on the footage. A single talking-head message can be 30 to 60 seconds. Shorts from a podcast earn more room: on the account this kit grew up on, clips of 60 to 90 seconds were watched and shared far more than clips under 50, as long as each was a full story with a turn and a payoff. Research on the platforms is mixed, so check your own numbers. Fewer and better beats more.

## The process

**1. Intake.** Copy the clip into a working folder. Never edit the original. Note length and orientation.

**2. Time the words.** One command listens to the clip and writes the words file:

    python3 <kit>/shared/tools/word_times.py --video clip.mp4 --out words.json

If you have a verbatim transcript (for example the master transcript of the podcast the clip came from), pass `--transcript`. Your text is kept and each word takes its time from the audio. Then read the sentences:

    python3 <kit>/reel/tools/reel.py words --words words.json

Read them against what the speaker says. Fix names and brand spellings in `words.json` before going on.

**3. Choose the cut.** Write the one-sentence story. Keep the lines that tell it and drop asides and repeats first.

**4. Write the recipe.** Copy `example/recipe.json`. Set `keep_sentences` to the sentence numbers you are keeping (or `"all"`), and the speaker's name under `title`. Then set the cut points from the word times:

    python3 <kit>/shared/tools/word_times.py --video clip.mp4 --out words.json --recipe recipe.json

That writes `spans`: each kept stretch starts in the silence before its first word and ends after its last word has died away. Set `end_xfade_secs` to the length of the silence after the last word (0.08 to 0.45), so the fade into the end card begins after the speaker has stopped.

**5. Render.** `python3 <kit>/reel/tools/reel.py render --recipe recipe.json`. It checks the brand pack first and stops with a list if anything is missing.

**6. The gate.** No short goes to the owner unless its finished file passes:

    python3 <kit>/reel/tools/check_short.py out/my-reel.mp4

It listens to the finished file and fails it for a fragment of another word at either end, a clip that runs into the next word or stops mid-sound, a last word that isn't the end of a sentence, a caption more than a quarter second from its word, and any word spoken but not captioned or captioned but not spoken. It lists repeated words for you to judge. Fix the recipe and render again until it prints PASS.

**7. Watch it like a viewer.** PASS means those mistakes are not in it. Then pull frames at the first second, each cut, the title and the last ten frames: the speaker's face should be still at the end. Read every opening and closing line once more as a stranger.

**8. Deliver** with a few plain lines on what changed, and one next step at most. For a batch, give each short an ID and keep a catalog (ID, file, source, speaker, topic). Put only finished, passed files in the folder the owner looks in, and everything else in a working folder beside it. A fixed short replaces its old file. Check each speaker label against the footage.

**9. Learn.** Write every note into the recording's notes file as it arrives and every ruling into the learnings file. A note on one short is a note on all of them: fix the same mistake in every clip from that footage before replying.

## Shorts from a podcast

- Read the whole transcript, then cut only the moments most worth sharing, and only from the episode the owner names. Join moments that belong together, including one person's confession and the other person's answer.
- Pull each clip with the long-form tool (`clip --from --to`), once per speaker (`--speaker`) when the short has a handoff, so the last word lands on the right face.
- Before extending a short, check the neighboring shorts so two don't share the same lines.
- Always rebuild the words from the clip's own audio with `word_times.py`. Master transcript times can sit a second off and can hide a stammer the speaker really said. Do not nudge offsets by hand.
- A wide listen smooths a repeated short word away. When a stammer is in doubt, listen to a tightly cropped second or two around it, twice with different crops, and look at the loudness in 10 ms steps: one word is one burst with silence on both sides.
- Cut a stammer between identical restart points, at the quietest frame, never inside continuous speech.
- The owner's notes come as times in the finished short. Pauses were squeezed out, so finished time is not source time. Walk the kept spans to convert, then confirm the spot against the audio.
- A fix found in the episode goes into every short cut from the same footage, and the other way round.

See `reference/captions.md` for the cut-point rules, the recipe fields and the quality checkpoint.

## After approval

When a batch is approved, move to the publish skill (`publish/SKILL.md`): captions for each platform in the account's own voice, the schedule, and the record of which file is behind which post. Scheduling and posting need the owner's yes.

## Requirements

ffmpeg with libass, Python 3.10+, `pillow`, `numpy`, `sherpa-onnx`. The Parakeet model is fetched by `setup.sh`. No API keys.
