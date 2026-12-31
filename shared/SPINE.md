# The spine

Every skill in this kit is the same loop with a different editor inside it. Read this once, then the skill's own SKILL.md.

## The loop

1. **Read the notes first. All of them.** The rules page, the learnings file to its last line, and every note the owner has given on this recording. See "Notes" below. The owner's past rulings outrank every default in the skill.
2. **Check the brand pack.** `python3 shared/tools/brand.py check <folder>`. If anything is missing, ask the owner for it and stop. Never substitute a generic logo, font or splash.
3. **Take stock.** Probe the footage, look at frames, and ask only what the files can't answer, one question at a time.
4. **Transcribe precisely.** Everything downstream depends on the words being right.
5. **Make the edit as data.** The cut is a plan file, never a one-off render. A revision changes the plan and re-renders only what moved.
6. **Pass the gate.** Each skill has checks that must pass before the owner sees anything. See "The gate" below.
7. **Show a cheap proof.** Nothing goes to full quality until the owner has watched a draft and said yes.
8. **Apply notes at their timecodes.** Map each note to the shot or word under it before changing anything. Several notes often share one root cause.
9. **Verify the delivered file,** then deliver.
10. **Write down what was learned.** Every ruling becomes a rule before the session ends, and you tell the owner in one line what you learned.

## Notes

The owner should never have to give the same note twice. In a month of real editing, most repeated notes were already written down. They had not been read.

- **One rules page that wins.** Keep the owner's current rules on one page at the top of the learnings file. When a ruling changes, change the line. Do not add a second line that disagrees with the first. The dated log underneath is history.
- **A notes file per recording.** Copy `shared/NOTES-template.md` into the project as `_edit/NOTES.md`. Write each note into it the moment the owner gives it: their words, the date, the file and the time it was about. Tick a note only after checking it in the finished file.
- **Read before working.** Every session starts by reading the rules page, the learnings file to its last line (the newest rulings are at the bottom), and the recording's notes file. Say in one line what you read.
- **A note on one is a note on all.** When the owner flags a mistake in one clip or episode, look for the same mistake in every other piece from that recording, fix them all in the same pass, and then reply.
- **Before anything goes back,** go down the whole notes file again in the rendered file. A fix that was planned and never applied looks exactly like a fix that failed.

## The gate

The first version the owner sees should be the last. Each skill has a gate, and nothing goes to the owner until it passes:

| Making | Gate |
| --- | --- |
| A podcast episode | `longform/tools/check_episode.py` prints READY |
| A short or reel | `reel/tools/check_short.py` prints PASS on the finished file |
| A testimonial video | `lint_edl.py` and `check_silent_talking.py` come back clean, then the checks in the skill's step 9 |

A gate has two halves. The first is measured from the edit or the finished file. The second is the list of things only a look or a listen can settle, and you write down what you looked at and what you fixed. A blank or a "yes" does not count.

When a mistake gets past the gate, fix the mistake, then teach the gate to catch it the same day.

## The rules that made the biggest difference

**A clean build log is not evidence.** The costliest mistakes came from testing one piece in isolation, declaring a fix done, and shipping a file that had not changed because a cache reused old work. The only test that counts is pulling audio or frames from the delivered file itself and comparing them to the previous version. Never say something is fixed unless it was checked in the finished file.

**Fix the rule, not the instance.** When the owner flags one bad cut, find the general cause and change the default so it can't recur. When they say a problem is everywhere, scan the whole piece and report the real scope as a count and a duration.

**A complete thought, always.** Nothing starts mid-sentence and nothing stops before the thought is finished, at any length. Read what is said right before the first line and right after the last one. Longer and clear beats shorter and confusing.

**The end sounds like an end and looks like one.** No next word starting, no breath in, no mouth opening. A last word that rises in pitch sounds unfinished.

**Never clip a word.** Every cut lands in measured silence, and the last word gets room to decay. Trimming to a bare word timestamp cuts off real sound as often as it leaves a stumble.

**Find noises by sound.** Speech models leave out coughs, throat clears and stammers, so a transcript will not show them. Look for them on each person's own microphone before the owner hears them.

**Word timings from long transcripts are approximate.** Re-time the words against each clip's own audio before captioning or cutting on them.

**Snap every time to the frame grid.** Unsnapped segments each run a frame long, and the drift adds up.

**Truth on screen.** Captions and titles come from what was said. Never arrange someone's words so they mean something that person didn't. Footage never stands in for a real person in the story. A product is shown with its real screen. The owner's real logo, never its name typed out.

**Say when you can't hear it.** You judge audio from transcripts, levels and silence maps, not by listening. Report any repair made that way as unverified by ear.

## Working with the owner

Assume they are not technical. Do every step yourself, explain in plain language, keep a visible task list, and say how long each stage takes before starting it. Long silences are the most common complaint, so send a short progress line at each stage.

Never post, upload, send or publish without an explicit yes. When they say "leave it," leave it.

Anything you write to the owner or put on screen: no em dashes, no emojis, no hashtags, unless they ask.

## Working in bursts

Many assistants can only run a command for a couple of minutes, and nothing keeps running between commands. Every long step in this kit is resumable: when a tool prints `MORE`, run the same command again until it prints `DONE`. Set `VIBE_BUDGET` to the number of seconds one command may run (default 155). Do not background a job and hope it survives. After any render, probe the output file before calling it finished, because a file cut off mid-write still looks complete.

Files kept in a synced cloud folder can be parked online and read as empty or locked. A render over such a file can report success and freeze on one frame. If a read fails oddly, check that the file is really on disk, and check a finished render by more than its length: frames from late in the file, not only the first minute.
