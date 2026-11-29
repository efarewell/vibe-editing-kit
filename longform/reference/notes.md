# Applying notes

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

## After every repair

Check the delivered file at the repaired spot, plus the dialogue on both sides of it, for dropouts and clipped speech. A cough removed from one mic can leave a hole in another voice. If you could not listen, say the repair is unverified by ear.
