---
name: vibe-publish
description: Take a finished video the rest of the way. Titles and descriptions for each platform, the audio podcast episode (Spotify, Apple Podcasts and the apps that follow the feed), the long-form video upload, and scheduling shorts through a scheduler or directly. Use for "publish the episode", "schedule the shorts", "write the titles and descriptions", "get this on Spotify", or when a fix has to replace something already scheduled.
---

# Publishing

Part of Vibe Video by Eric Farewell.

Editing ends with a file. This skill gets that file in front of people: the audio episode in podcast apps, the full video on its host, and the shorts on a schedule, each with words written for the place it is going.

Read `shared/SPINE.md` and your learnings file before anything else.

## The rule that shapes everything

**You prepare. The owner publishes.** Every post, upload, schedule, share setting and invite needs the owner's yes in the conversation, for that specific thing. "Publish it" in their request counts for that one item. A yes for one batch does not carry to the next.

Work right up to the last step and stop there: the review screen, the filled-in form, the schedule laid out as a list. Then ask.

Never type a password or a verification code. If a site needs a sign-in, the owner signs in.

## What goes where

| Finished thing | Where it goes | Read |
| --- | --- | --- |
| Full episode, as sound | A podcast host. Spotify, Apple Podcasts and the other apps read its feed | `reference/podcast.md` |
| Full episode, as video | A video host such as YouTube | `reference/video.md` |
| Shorts and reels | Instagram, Facebook, TikTok, YouTube Shorts, LinkedIn, through a scheduler or posted directly | `reference/shorts.md` |
| The words for all of them | Titles, descriptions, captions | `reference/copy.md` |

## The process

**1. Confirm what is finished.** Only publish files the owner has approved. For shorts, run the quality audit first (`reel/tools/audit_shorts.py`): nothing built below the current quality level goes out.

**2. Check who is in it.** Anything that touches a person's health, family loss, marriage or money needs that person's yes before it posts, not only the owner's. If the owner says someone has given their blessing, that is enough. Clients and members stay unnamed unless the owner says otherwise.

**3. Write the words.** `reference/copy.md`. One set per platform, in the voice the account already uses. Show the owner the full set before anything is scheduled.

**4. Prepare each destination.** Follow the reference for it. Fill in everything, attach everything, and stop at the last step.

**5. Ask, then publish.** One clear question that lists what will go out, where and when.

**6. Record it.** `python3 tools/manifest.py add ...` for every post. This is how a fix next week finds what it has to replace.

**7. Confirm it landed.** Look at the scheduler or the host and check each item shows its media and its time. A post that was accepted is not the same as a post that is ready.

**8. Learn.** Add every ruling to the learnings file: the posting times that worked, the voice per platform, the handles, who needs to approve what.

## When something already scheduled needs fixing

Accurate captions and in-sync sound matter more than keeping a date.

1. Hold the affected posts by setting them to draft, keeping their dates. `tools/manifest.py status --set held`.
2. Repair and re-render.
3. Swap the media, check it, and turn the posts back on with the owner's yes.
4. For posts already live, the owner decides one by one whether to replace them.

## Tools

| Tool | What it does |
| --- | --- |
| `tools/podcast_audio.py` | Makes a podcast-ready MP3 from the finished video, with art and tags, and measures the result |
| `tools/manifest.py` | Records which file is behind which post |
| `longform/tools/longform.py captions` | Writes an .srt caption file of the episode for the video host |
| `reel/tools/audit_shorts.py` | Lists shorts built before the latest caption or sync fix |

## What this skill does not do

- Publish on its own. See the rule above.
- Reach every platform. It works through whatever connections your assistant has: a scheduler connector, a browser the owner is signed in to, or the owner's own hands for the last click.
- Invent results. Do not write "our most popular episode" or any number that isn't in front of you.
