# The spine

Every skill in this kit is the same loop with a different editor inside it. Read this once, then the skill's own SKILL.md.

## The loop

1. **Read the learnings file first.** The owner's past rulings outrank every default in the skill.
2. **Check the brand pack.** `python3 shared/tools/brand.py check <folder>`. If anything is missing, ask the owner for it and stop. Never substitute a generic logo, font or splash.
3. **Take stock.** Probe the footage, look at frames, and ask only what the files can't answer, one question at a time.
4. **Transcribe precisely.** Everything downstream depends on the words being right.
5. **Make the edit as data.** The cut is a plan file, never a one-off render. A revision changes the plan and re-renders only what moved.
6. **Show a cheap proof.** Nothing goes to full quality until the owner has watched a draft and said yes.
7. **Apply notes at their timecodes.** Map each note to the shot or word under it before changing anything. Several notes often share one root cause.
8. **Verify the delivered file,** then deliver.
9. **Write down what was learned.** Every ruling becomes a dated, one-line rule before the session ends, and you tell the owner in one line what you learned.

## The rules that made the biggest difference

**A clean build log is not evidence.** The costliest mistakes came from testing one piece in isolation, declaring a fix done, and shipping a file that had not changed because a cache reused old work. The only test that counts is pulling audio or frames from the delivered file itself and comparing them to the previous version.

**Fix the rule, not the instance.** When the owner flags one bad cut, find the general cause and change the default so it can't recur. When they say a problem is everywhere, scan the whole piece and report the real scope as a count and a duration.

**Never clip a word.** Every cut lands in measured silence, and the last word gets room to decay. Trimming to a bare word timestamp cuts off real sound as often as it leaves a stumble.

**Word timings from long transcripts are approximate.** Re-time the words against each clip's own audio before captioning or cutting on them.

**Snap every time to the frame grid.** Unsnapped segments each run a frame long, and the drift adds up.

**Truth on screen.** Captions and titles come from what was said. Footage never stands in for a real person in the story. A product is shown with its real screen.

**Say when you can't hear it.** You judge audio from transcripts, levels and silence maps, not by listening. Report any repair made that way as unverified by ear.

**A complete thought, always.** Nothing ends mid-sentence, at any length.

## Working with the owner

Assume they are not technical. Do every step yourself, explain in plain language, keep a visible task list, and say how long each stage takes before starting it. Long silences are the most common complaint, so send a short progress line at each stage.

Never post, upload, send or publish without an explicit yes. When they say "leave it," leave it.

Anything you write to the owner or put on screen: no em dashes, no emojis, no hashtags, unless they ask.

## Working in bursts

Many assistants can only run a command for a couple of minutes, and nothing keeps running between commands. Every long step in this kit is resumable: when a tool prints `MORE`, run the same command again until it prints `DONE`. Set `VIBE_BUDGET` to the number of seconds one command may run (default 155). Do not background a job and hope it survives. After any render, probe the output file before calling it finished, because a file cut off mid-write still looks complete.
