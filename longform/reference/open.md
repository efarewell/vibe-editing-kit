# The open: trailer, splash, intro, sting, titles

An episode that starts on "are we recording?" loses people. The open is built after the cut is approved, and it always plays in this order:

1. **Trailer.** One short story from the episode, about 30 to 50 seconds.
2. **Brand splash.** From the brand pack.
3. **Host intro.** The recorded welcome, if there is one.
4. **Short sting.** A different, shorter clip than the splash. It only plays when there is an intro.
5. **The conversation,** opening on the wide.

The two splashes must never be the same clip. The brand checker enforces it.

## The trailer: story first

The trailer is the most important editorial decision in the episode. It decides whether a stranger stays. The tool will cut any lines you hand it, so the thinking has to happen before the command. Never build a trailer from convenient or placeholder lines, not even for a test: a trailer of irrelevant clips tells the owner nothing about whether the open works.

An earlier version of this page said to choose the six best lines and order them to build. That made trailers that sounded impressive and told nothing. Short fragments stacked together read as bragging, because the humility, the joke and the reason live in the words between them. What works is one story.

**1. Read the whole transcript first.** Every minute, with one question: what is the one story here that would make a stranger stay?

**2. Write the story in one sentence.** A low point or a claim, what it cost, the turn, and the question it leaves open. If you can't write the sentence, you don't have a trailer yet.

**3. Choose 4 to 10 whole thoughts that tell that story in order.**

- Every line is caused by the line before it: a question, its answer, a twist, an example, the question it leaves. If a line needs context the viewer doesn't have, cut it.
- One person's story opens. The other person's question or answer follows. Not two personal stories back to back. When they disagree, lead with one position and bring the other in as the counter.
- Use the real question from the conversation and the real answer to it. Never join a question to a different answer.
- Authentic beats impressive. A money figure or an achievement appears once, with the words that explain or undercut it. No lists of achievements.
- Skip a story that needs setup the trailer can't give. Keep the human detail that carries it, and a one-word reply when it is the answer.
- Leave out a line that sounds harsh or boastful without its context, and anything the speaker would not want as their headline. Anything about health, family loss or a marriage ending gets the speaker's or the owner's yes before it goes in a trailer.
- No swearing in the trailer.
- Do not give away the episode's answer. End on a finished sentence or an open question.

**4. Read the script cold, as a stranger.** What is it about? Is it true to the people in it? Would you stay?

**5. Show the owner the script, in order, with the reason for each line,** before building anything. Aim for about 30 to 50 seconds. The tool warns outside 25 to 55.

## The trailer: then the cut

- **Whole sentences.** Every line ends on punctuation, with the last sound fully gone and no half breath after it. If the end is glued to the next word, take the next sentence too or choose another line.
- **Every line starts from silence.** If the first word is glued to the one before, start a word earlier or find another take of the idea.
- **Prefer one unbroken take** to a line with its pauses cut out. Never put two takes from the same camera and angle back to back.
- **Hold steady.** One framing per thought. A slow drift inside a shot is good. Hard punch-ins and quick in-and-out framing are too much. Change framing only between sentences, about every four seconds, and use the wide for variety.
- **Hard cuts, nothing moody.** No crossfades between lines and no fades to black.
- **Nobody's mouth moves in silence.** Every face on screen is speaking in sync or still. Never force a reaction shot.
- **Fast handoffs.** About 0.2 seconds from the end of one person's line to the start of the next, with the music running through. Give a landing line about one beat before the other person comes in. Give the last line about 0.6 seconds.
- **Hold the last speaker on screen until the title.** No framing change on the closing line. A last word that rises in pitch sounds unfinished however it is trimmed: choose a line that falls.
- **Music is a real track the owner picks by ear.** The kit does not generate music, and a synthesized bed sounds like one. Offer the same trailer cut to three or four tracks and let them choose. Skip tracks whose page mentions a content claim system. One theme across episodes makes a show.
- **The title carries the owner's real logo,** never its name typed out.

After building, transcribe the finished trailer and read it back. Check every edge on a spectrogram or a level trace, because a transcript hides a stumble.

## Building it

    python3 "$K" trailer --ep "$EP" --lines "12:40-12:46; 25:10-25:15.5; 31:02-31:07" --music <file>
    python3 "$K" open    --ep "$EP" --intro-src "1:28:39.6-1:29:00.5" --intro-cam cam1
    python3 "$K" titles  --ep "$EP"
    python3 "$K" proof   --ep "$EP"

- `--lines` takes proof times. Each end snaps to the nearest silence, so no word is clipped. A line that was trimmed out of the episode can still be used; it is pulled straight from the footage.
- `--tight` puts every trailer line on the speaker's close-up.
- `--music` is a file the owner supplies. The bed is leveled to sit about 13 dB under the voices and is gone by the time the last line starts. The kit does not generate music.
- This version cuts each line straight, in the order you give. The slow drift, the beat-matched handoffs and a title card at the end are not built in yet; finish those in the editor from the exported timeline.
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
