# Applying notes

Write every note into the recording's `_edit/NOTES.md` the moment it arrives: the owner's words, the date, the file and the time. That file is read in full at the start of every session and checked line by line, in the rendered file, before anything goes back. It is how a note given once stays given.

The owner's times are always proof times: what their player showed on the version they watched. The tool maps them to the footage, including the length of the open. After several edits in a row, keep anchoring to the version they watched.

| Note | Command |
| --- | --- |
| "24:16 cut 5 seconds" | automatic through `notes`, or `cut --at 24:16 --secs 5` |
| "cut from 3:10 to 3:42" | `cut --at 3:10 --to 3:42` |
| "pause is too long" | `silence --at 0:11 --keep 0.5` |
| "stay on the wide here", "show Sam" | `cam --at 5:02 --cam cam3 --secs 6` |
| changed their mind | `undo` |
| "what's at 12:30?" | `context --at 12:30` |

Never re-read the whole transcript for a note. `context --at` prints what you need.

## Reading notes well

- Several notes are often one root cause. Fix the rule, then check the whole episode for the same thing.
- A note on one episode is a note on all of them. Look for the same mistake in every episode and short from that recording, in the same pass, before replying.
- Some notes name a sound the transcript doesn't show: a stumble, a thump, a laugh. Look for it by sound and on the picture. If it still can't be found, say so for that one note, show the owner the lines around it so they can mark the spot, and keep going with the rest.
- "Still repeats" usually means the speaker said a thought weakly, then said it again better. Cut the first phrasing whole and land on the second.
- When a note says a problem is everywhere, scan for every instance and report the count.
- When something could go either way (charming or cuttable), keep it, say you kept it, and ask.
- Say plainly which bits you cut and why.

## Notes on a timeline the owner edited by hand

If the owner has been cutting in their editor, their timeline is now the truth.

1. Export that timeline from the editor and read it before changing anything.
2. Carry their trims, crops and added clips forward. Never overwrite manual work with a fresh export.
3. Deliver revisions as a separately named project.

## Editor timecode is not wall-clock time

At 23.976 frames per second, an editor's `HH:MM:SS:FF` counts 24 frames per nominal second. Convert before mapping a note:

    real seconds = (HH*3600 + MM*60 + SS) * 24 + FF, then multiplied by 1001 / 24000

By 36 minutes the naive reading is 2.2 seconds early.

## Mapping a time to the footage

`context --at` does it for you. If you ever do it by hand, walk the live shot list and add up each shot's length until you reach the time, then check the answer against a real shot boundary. A quick formula that lands a second off does not crash; it splices mid-word.

## After every repair

Check the delivered file at the repaired spot, plus the dialogue on both sides of it, for dropouts and clipped speech. A cough removed from one mic can leave a hole in another voice. If you could not listen, say the repair is unverified by ear.
