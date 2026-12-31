# Captions, cut points and the quality checkpoint

Accurate captions and in-sync sound are the two things a viewer notices first. Everything here protects them.

## Word times come from the clip itself

A transcript of a long recording times words by spreading each sentence across its length. Inside a long turn a word can sit a second off. Always time words against the clip's own audio (`shared/tools/word_times.py`) before captioning or cutting on them.

- A word at the very start or end that is not in the clip's audio is dropped, never guessed.
- If fewer than 90 percent of words are confirmed by the audio, read the transcript against the clip before rendering.
- A speech model will fill in a clipped first word and drop a quiet last one. Do not use it as the only check of an edge; look at the levels too.

## Where a cut lands

- **Start** in the silence before the first word, never on it.
- **End** after the last word has decayed. A bare word-end time cuts off real sound. If the raw clip ends within a few hundredths of a second of the word, keep everything up to 10 to 20 ms before the clip's own end.
- **A glitch at a cut** usually means the end landed just past the quietest point and caught the start of the next word. Scan the gap in 5 to 10 ms steps and move the cut to the true trough.
- **A stray "um" at the end** is either the next word's onset (the next sentence follows with no gap) or another speaker's "mm-hmm." Check the master transcript for both, then trim to before it, even at the cost of a few milliseconds of the last word's tail.
- **Every span is snapped to whole frames.** A segment that runs one frame long adds about 33 ms of drift per cut.

## Recipe fields

| Field | What it does |
| --- | --- |
| `video`, `words`, `brand`, `out` | The clip, its words file, the brand pack folder, the output file |
| `style` | `"bold"` for two or three word all-caps captions |
| `keep_sentences` | A list of sentence numbers, or `"all"` |
| `start_at_word` | Open on this word, skipping what comes before |
| `spans` | Exact `[start, end]` source times per kept stretch. Set by `word_times.py --recipe` |
| `keep_pause` | Pauses longer than this are tightened to it. Default 0.22. Use about 1.0 for podcast footage, where a quarter second chops natural pauses into jump cuts |
| `excise` | `[start, end]` ranges to cut out regardless of silence: a cough, a stumble |
| `mute` | `[start, end]` ranges to silence in place. Pair with starring the word in `words.json` |
| `title` | `{"name": "...", "role": "...", "start": 0.8, "secs": 4.8, "logo": true}`. Role defaults to the brand pack's |
| `end_card_secs` | Length of the end card |
| `end_xfade_secs` | Length of the fade into the end card, default 0.45. Set it to the silence after the last word so the card never starts while the speaker is still talking |

## The gate

`tools/check_short.py <finished file>` listens to the finished short and compares it with the captions on screen. Deliver only on PASS.

- It reads `head.mov` and `captions.ass` from the `<name>_work` folder beside the file. If you move the work folder, pass `--head` and `--captions`.
- Edge checks use `head.mov`, the cut before the loudness pass, because that pass lifts room tone and hides a fragment.
- When it reports a word spoken but not captioned, the speaker usually said something the transcript smoothed over: a restart, a repeated word, an "and" at the head. Decide whether it belongs. Cut it with `excise`, or add it to `words.json` and render again.
- When it lists repeated words, read the transcript. Said twice on purpose is fine. Said twice by accident is a stammer to cut.

## Known traps

- **A master transcript can hide what was really said.** A speaker starts a phrase, stops and restarts, and only the clean take is written down. The audio still holds the stammer, so every caption after it runs late and the offset grows. Time the words from the clip itself and read the difference.
- **A word next to a cut can vanish from the captions.** After re-timing, a word whose time straddles an `excise` range is dropped. Clamp its end to the start of the range, or its start to the end.
- **A wide listen is not proof a stammer is gone.** The model tidies "or, or, or" into one "or" when it has context. Check a tight crop and the loudness.

- **A caption word goes missing.** A silence inside one word's own time bounds, longer than `keep_pause`, gets squeezed and can swallow the word. Find the silence around the missing word and set `keep_pause` just above its length, after checking that the change doesn't skip a real pause elsewhere.
- **A mute can click.** It is a hard silence. Say so when you deliver, since you cannot hear it.
- **After editing a recipe, print it back** before calling a fix done. A fix that was planned and never written looks exactly like a fix that failed.
- **Checking a fix in the finished file:** look near the end of the finished file's own length, minus the end card. A source time lands in the wrong place once pauses have been squeezed.
- **Captions can still drift on fast or heavily paused speech.** Say which shorts are affected. Do not present them as exact.

## The quality checkpoint

When the tool gets materially better at captions or sync, older renders are worse than they need to be, and some may be scheduled to publish.

- `tools/quality_fixes.json` lists numbered levels, one per material fix. Add a level whenever a fix changes what viewers see or hear.
- Every render writes `<file>.build.json` beside the output: quality level, recipe, whether words were timed from the clip, and the measured drift between picture and sound.
- Keep a `publish_manifest.json` linking each local file to its scheduled post. Add to it every time something is scheduled.
- `tools/audit_shorts.py --roots <folders>` lists files built below the latest level, split into not yet published, already published and not scheduled.
- Ask the owner one question: repair the not-yet-published files (recommended), everything, or nothing. Hold affected posts as drafts with their dates kept, swap the media, and turn them back on. For posts already live, the owner decides one by one.
