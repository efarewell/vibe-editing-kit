# The open: trailer, splash, intro, sting, titles

An episode that starts on "are we recording?" loses people. The open is built after the cut is approved, and it always plays in this order:

1. **Trailer.** The best lines of the episode, about 28 seconds.
2. **Brand splash.** From the brand pack.
3. **Host intro.** The recorded welcome, if there is one.
4. **Short sting.** A different, shorter clip than the splash. It only plays when there is an intro.
5. **The conversation,** opening on the wide.

The two splashes must never be the same clip. The brand checker enforces it.

## Choosing trailer lines

Read the transcript (`script`) with one question: which six lines would make a stranger stay?

- Each line stands alone and is a whole sentence or a clean clause.
- Alternate speakers so the viewer meets everyone.
- Raise questions the episode answers. Do not give away the best answer.
- End on a button: the line that lands hardest, short enough to remember.
- Leave out anything the speaker would not want as their headline. A vulnerable admission can live in the episode without being the hook. When in doubt, ask the owner.
- Aim for about 28 seconds across six lines. The tool warns outside 15 to 45.

Show the owner the list with times before building it.

## Building it

    python3 "$K" trailer --ep "$EP" --lines "12:40-12:46; 25:10-25:15.5; 31:02-31:07" --music <file>
    python3 "$K" open    --ep "$EP" --intro-src "1:28:39.6-1:29:00.5" --intro-cam cam1
    python3 "$K" titles  --ep "$EP"
    python3 "$K" proof   --ep "$EP"

- `--lines` takes proof times. Each end snaps to the nearest silence, so no word is clipped. A line that was trimmed out of the episode can still be used; it is pulled straight from the footage.
- `--tight` puts every trailer line on the speaker's close-up.
- `--music` is optional and is a file the owner supplies. The bed is leveled to sit about 13 dB under the voices and is gone by the time the last line starts. The kit does not generate music.
- The trailer carries an "On this episode of" caption with the real logo unless you pass `--no-caption`.
- `--intro-src` takes footage times (the intro is usually recorded outside the conversation), not proof times.
- `trailer --clear`, `open --no-intro` and `open --clear` take parts away.

After `open`, the tool prints where each part starts. The open's length is added to every proof time from then on, so the owner's notes on the next proof still land in the right place.

## Getting line edges exact

Word timestamps from a long transcript can be a second or more off inside a long turn. The tool snaps to silence, but check the result:

- Transcribe the rendered trailer with `shared/tools/transcribe_clips.py` and read it against the lines you chose. Every line should start and end whole.
- If a line starts mid-word or drags in the next one, nudge its time by a few tenths and rebuild.

## Name titles

`titles` places a lower third on each speaker's first sustained close-up, while they are the one talking. The name comes from `full_name` in the episode config and the role from the brand pack's `titles` (or `title` in the config).

- A title only goes on a close-up long enough to hold it. If a speaker has none yet, the tool says so; adjust the cut or use `cam` to give them one.
- Titles are drawn into proofs and finals and placed on the track above the picture in every exported timeline, so the owner can move them.
- After any edit that moves or shortens the shot under a title, run `titles` again.
- The same renderer makes titles for shorts (`shared/tools/titles.py short`), so a name looks the same everywhere.

## In the editor

`export` lays the open out as ordinary clips: trailer shots, splash, intro, sting, then the episode, with the caption and titles on the track above and the trailer music underneath. Everything the timeline needs is copied inside the episode folder so the project moves as one piece.
