# What has been tested

Version one was built 2026-11-29. The December update was built 2026-12-30. This is an honest record, so you know what to trust and what to try first.

## Tested and passing

| What | How |
| --- | --- |
| Brand checker | Refuses the empty template with a full list of what is missing. Passes a complete pack. Rejects a sting that is the same file as the splash |
| Long-form: name titles | Placed on a first sustained close-up, drawn into the proof and the final, checked by eye |
| Long-form: trailer, splash, intro, sting | Built on a 100 second slice of a real four-camera episode. Order, caption and logo checked by eye. Picture and sound within 3 ms at the end |
| Long-form: trailer music | Bed measured about 13 dB under dialogue level and silent before the last line starts |
| Long-form: notes after an open | A "cut 2 seconds" note at a proof time landed on the right footage with the open in front |
| Long-form: proof and final | Both rendered with the open and titles. Frame count and audio length match |
| Long-form: timelines | Final Cut Pro, Premiere Pro and DaVinci Resolve files written from one cut. All three are well-formed and load in OpenTimelineIO with the right clip counts and length |
| Long-form: vertical clip | Cut from the episode, then titled with the shared title tool |
| Reel: word timing | Parakeet timed 112 words of a real 37 second clip in about 4 seconds |
| Reel: render | Captions, name title, logo and end card from a test brand pack. Drift between picture and sound 3 ms |
| Testimonial: edit engine | Rebuilt a real five-cut project from its plan. All five edit lists came out byte for byte identical to the original tool's |
| Testimonial: rule checks | Lint and the no-silent-talking check both pass on those edit lists |
| Testimonial: brand | End card and caption style take logo, fonts, accent color and web address from the brand pack |
| Publish: podcast audio | A finished video became a tagged MP3 with art at -16.3 LUFS and -1.5 dBFS true peak. Non-square art is refused |
| Publish: post record | Added, held and listed a post in the manifest. The shorts audit reads it |
| Publish: caption file | An .srt written for a full 38 minute cut, with times starting after the open |
| Episode gate (added 2026-12-30) | Run beside the working gate it came from on seven real episodes cut from one recording. Every measured finding matched apart from three: two depend on features the working tool has and this copy does not, and one came from how the test converted that tool's trailer format. On a made-up episode it caught a planted flash, a wrong person on screen and production talk, then printed READY once they were fixed and the looked-at record was filled in. A blank record is refused |
| Edit audit (added 2026-12-30) | Its report on those seven real episodes was identical to the working tool's, line for line. On the made-up episode it covered a same-camera jump with the wide |
| Shorts gate (added 2026-12-30) | Passed a real 95 second short that the working gate had passed, with captions within 0.06 seconds of the speech. On test clips built from sample speech it passed two clean ones (one caption per phrase, and one event per spoken word) and failed five with planted mistakes: a fragment before the first word, sound after the last word, a clip cut off mid-word, a missing caption word, and captions 0.7 seconds late |
| Reel: end card fade | `end_xfade_secs` is the same line the working tool has used since 2026-12-12. Not rendered again in this copy |
| Privacy | No names, places, accounts or local paths from the source project remain in any file. Swept again on 2026-12-30 |

## Not yet tested

- **Opening the timelines in Premiere Pro and DaVinci Resolve.** The files are valid, but neither app has imported one yet. Final Cut Pro's format is the one used on real episodes, and this version adds the open and titles to it, which also has not been opened in Final Cut.
- **`setup.sh` from start to finish on a clean machine.** Every download address was checked and one model was fetched and used.
- **The early long-form steps** (probe, sync, audio, turns, transcribe, plan) in this copy. They are unchanged from the working tool apart from where the speech models live.
- **A full testimonial render** through `build.py` with a new brand pack. The pieces that changed were tested one by one.
- **A second splash-free path.** An episode with no trailer and no intro has no open, which is the behavior from before this version.

- **The December written rules as a whole.** The trailer method, the sound check, the several-episodes page and the event promo section were learned on real work and written down here. Where a rule has no tool behind it in this copy, the skill says so. Nobody has yet followed these pages cold, start to finish, on a new recording.
- **The gates on other people's footage.** They were tested on one show's recordings and on made-up cases. Different rooms, microphones and caption styles may trip them.

- **The publish steps on live accounts.** The podcast and scheduler guidance comes from publishing real episodes and a real batch of shorts by hand and through a scheduler, before this kit existed. The video host steps in `publish/reference/video.md` are general practice and have not been run with this kit.

## First things to try

1. Run `./setup.sh` on your machine and tell the kit's author what broke.
2. Export one episode and open the timeline in your editor.
3. Build your brand pack and render one short.
