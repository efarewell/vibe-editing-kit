# Cleaning speech

This is the part the owner hears. A testimonial that stumbles, stutters or ends half a word early sounds edited, and the viewer stops believing it.

## What comes out

- Stumbles and false starts ("I tend to be a l-... lone...")
- Fillers ("uh", "um") and throat clears
- Stutters and repeated words ("in your in your")
- Anyone else's voice between the speaker's words, including the interviewer
- Dead air. A long hesitation tightens to a natural breath, about 0.2 seconds

## What never happens

- **A clipped word.** Every piece ends on a complete thought, and the last word of a share is whole.
- **A splice inside a sentence.** Join only at a full stop, and keep a breath of the speaker's own room tone between the two sentences. Covering the join with footage and matching the pace does not save it. Fix the words, not the polish.
- **A cut inside a slurred word.** If the speaker fumbles the end of a thought, find where they say it cleanly, or use a different line.
- **A face that flickers.** A shot of a face under about 0.7 seconds between two pieces reads as a glitch. Keep the hesitation inside its piece instead of cutting it out.

## Finding each cut point

Work through every edge of every piece.

1. **Map the energy** in 10 ms steps (`audio_probe.py`). Cut in silence wherever there is silence.
2. **Anything loud that no transcribed word covers** is a filler, a throat clear, a laugh or someone else. Take it out with an internal cut.
3. **Where speech is continuous,** cut on the seams speech gives you. A fricative (s, th) is a hiss at 4 to 5 kHz. A nasal (m, n) is a dip in brightness. A stop (t, d, p) has a short silent closure.
4. **Judge the cut with the speech model, in context** (`asr_check.py`): play the previous speaker's end, the real gap, then the candidate. Keep the cut only if the words come back exactly as intended.

## How far to trust the speech model

It is a good judge of a cut only in context. A short clip on its own makes it invent words. A long window makes it guess a leading word. Always test with what really comes before.

## Handoffs

- Cut to a new speaker as they start talking, within about a tenth of a second of the first word. The pause between speakers plays over the outgoing footage or the outgoing speaker, never the incoming face waiting.
- The same speaker twice in a row starts the second answer on footage, so the framing doesn't jump.
- A jump cut that stays on a face gets a punch-in of about 18 percent, so it reads as a second camera. One under footage needs nothing.
- The gap between two speakers only ever shows a side that is silent in the source. The engine handles this, and `check_silent_talking.py` proves it.

## The final check

Transcribe the finished voice track and read it against the intended text, line by line. No "uh", no stumble, no stutter, no clipped word, no throat clear. This is the check that catches what every earlier step missed.

## The mix

Voices at the front. Music ducked under voices. Scene sound about 10 dB under the music. Final loudness -14 LUFS, true peak -1.5 dB. When a cut is longer than the track, loop the music at a matched section with a short crossfade. Pass `level=0` to ffmpeg's `alimiter`, or it normalizes on its own and a subtle ambience comes out loud.
