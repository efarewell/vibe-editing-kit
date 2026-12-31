# Several episodes from one recording

Two people sit down and work through a list of questions for an hour or two. That recording is several episodes of 5 to 18 minutes, one question each. They pull far more clicks than a full episode and lose viewers far faster, so the first 30 seconds earn the rest.

Everything in the long-form skill applies. This page is what's different.

## Splitting the recording

- Each question is its own section in `episode.json`, named for its subject, with its own proof, notes and output. Give each a section number that has never been used on that recording.
- Two questions that run into each other can be one episode. Propose the split and let the owner merge.
- When a question is asked and answered thinly, then asked again and answered properly, the second pass airs and the first is cut. The same holds inside a sentence: when someone states a thought weakly and restates it stronger, cut the first phrasing whole and land on the second.
- The hosts' own cues on the recording are instructions. When one says to cut a section, cut from that line to where the next question starts. Cut production talk inside answers too: time checks, "let's make this one longer", title ideas.
- Hold out anything the owner hasn't ruled on (a sensitive story, a tangent) as its own labeled section and ask. Mark an episode they want to see before deciding to post in its section name, so the proof file says so.

## What an episode is, in order

1. The trailer, 30 to 50 seconds (`open.md`).
2. The question.
3. The conversation.
4. The end: about a second of air after the last word. No fade.

Name titles go on each speaker only while that speaker is on screen, for their full length or not at all. A title that outlives its shot ends up labeling the wrong person. Run `titles` again after any edit near the open.

## The open: who asks, who answers

- Open with the questioner posing the best version of the question in their own words, with a stake, then let the other person lead. A flat read off a phone is not the open.
- Read the whole section first. The asker often re-poses the question later, more personally, and that is the open.
- Within the first 30 seconds after the trailer, the viewer has heard the question with its stake and the answerer's sharpest, most personal line. Trim any warm-up in front of it.
- Open on a person in trouble, not an idea. Answers that start with a scene or a stake hold. Answers that start with a principle lose people.
- No swearing in the trailer or the open.

## Camera

- A wide about every 45 to 60 seconds on average, for shared laughter, quick back and forth, or to cover a cut. Never as a timer.
- A cut to the listener needs a real reaction. Neutral listening: stay on the speaker or go wide.
- When someone answers back or laughs big inside the other's story, go to them from their first word through the laugh, then back.
- Stay tight on someone saying something vulnerable. This beats the wide rule and the jump-cut rule.
- For the closing exchange, get to the last speaker's close-up as they start and stay there. Close on them or on a calm wide. Let a closing laugh finish. No fade.

`tools/audit_edit.py` does the filler, empty cutaway, flicker and same-camera passes. `tools/check_episode.py` is the gate.

## Sound

Loudness for a sit-and-listen episode is about -16 to -18 LUFS, not the -14 used for shorts. Do the full sound check in `audio.md` on every episode: coughs by sound, hum, short responses, the end.

## The title and the shorts

- The title promises what the first 30 seconds deliver. State the person's problem in plain words. A name-drop title pulls clicks the open can't keep.
- While cutting, mark the strongest answer in each section for the shorts. Carry every fix made in an episode to the shorts cut from the same footage.

## What this version does not do

The lockup laid over the opening picture, a small logo watermark through the episode, and an end screen that asks one question from the episode are part of the method this came from. They are not in the tool yet. Add them in the editor from the exported timeline.
