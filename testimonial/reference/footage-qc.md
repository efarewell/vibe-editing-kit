# Choosing footage

Every clip earns its place: it fits the line, it's in focus, it's steady as shot, it's smooth, well lit, shot in the frame's orientation, and long enough to register.

## What the scores mean

`qc.py` writes these per clip. Treat them as a first filter, then look.

| Flag | Meaning |
| --- | --- |
| LOWFPS | Average frame rate under 20. It reads as choppy. Replace it |
| SHAKY | Inside the window used, frame-to-frame motion change above 1.5, or a spike above 6.5 |
| SOFT | Sharpness (75th percentile at 320 px) under 350 |
| Judder | Source frame rate times speed under 23 (16 for a near-static shot). Never slow a clip below a smooth rate |

Shake numbers are unreliable when water or waves fill the frame, and for clips taken from long handheld compilation reels. Scan those windows with `surfscan.py` (it measures a horizon band) and look at them. Prefer the per-file videos.

## The rules

- **It fits the story.** Watch every clip through its whole window. No mishap under a line about being supported. Nothing that contradicts the words.
- **To the last frame.** Handheld clips often end in a bump or a tumble. End the clip before it.
- **No empty frames.** A shot of only sand, only sky, a pocket or a blur comes out.
- **Never repeat.** Not the same clip, not the same scene twice in one video, not two takes of one moment back to back. Two different files of the same moment count as a repeat. Consecutive file numbers are usually the same scene.
- **No warp.** Stabilization that makes a subject jump, or a clip that pulses in exposure, gets replaced. Light stabilization is only for a small bump in an otherwise calm shot.
- **Match exposure across a cut.** Don't cut from one beautiful wide to another at a different exposure. Slow the first one and let it carry the moment.
- **Lighting belongs.** Replace a clip whose light or color doesn't fit the clips around it.
- **Use the frame's own orientation.** A portrait clip cropped into a 16:9 frame reads as too zoomed in.

## Live Photos

They are fine as footage, treated as photos that move.

- Use the steadiest window. The engine picks it from the scores.
- About 2.5 seconds on screen at most.
- Never two back to back. They jump at the cut. Alternate with real video.
- Never stretch one until it stutters or loops like a boomerang.

## Stills

- Group photos are welcome when they are the best shot of a moment. Pick the sharpest of a burst and make sure nobody is mid-blink.
- Convert phone photos from Display P3 to sRGB before using them.
- A still gets a very slow push, about 4 percent over the hold, so it doesn't feel frozen.

## Holds

- Under someone talking, no clip stays much over 3 to 3.5 seconds. Cover what needs covering and get back to the face.
- Two quick clips in 2 to 3 seconds read as choppy. One clip per short cutaway.
- Montage breaks between acts are the exception: 4 to 5 seconds of the best moving footage.

## Color

Make it look like one camera, and keep it vivid. Phone footage usually needs deeper blacks and more contrast after HDR tone mapping. The main camera usually needs a modest lift. Test grades on interview frames side by side before rendering anything, and let the owner choose. The grades in `render_all.py` are starting points, not law.

## Verticals

Vertical versions are their own edits: vertical-native footage, a story that goes deeper, and none of the horizontal's picks. The vertical end photo shows everyone, fitted whole to the frame width over a soft blurred fill of itself.

## Open and close

- Open with a slow fade up from black, about 1.5 seconds, onto an establishing shot of the group. Not a selfie.
- Put the most fun moment near the very end, with its own sound, right before the end card.
- Close on a still group photo under the end card. Check who is in it before using it.
- Every version ends with the call to action on the end screen, with no face under it.

## Rendering notes

- Retime and drop to the output frame rate before tone mapping and grading. The other order is several times slower on high-frame-rate HDR clips.
- Derive durations from frame counts, never from a stored duration field.
- When pushing files to another machine, verify each by checksum before running anything that depends on it.
