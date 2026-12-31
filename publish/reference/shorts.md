# Scheduling shorts

A batch of approved shorts goes out one at a time, on a rhythm, each with words written for its platform.

## Two ways to post

**Through a scheduler.** A scheduling service (Metricool, Buffer, Later and others) holds the queue and posts for you. If your assistant has a connection to it, the assistant can read the account's history, find its best posting times, create the posts, and hold or swap them later. This is the better path for a batch.

**Directly.** The owner posts from their phone or the platform's own site, or the assistant fills in the platform's upload form in a browser the owner is signed in to and stops before the post button. Use this for a single piece, or when a platform feature is not available through the scheduler.

Either way, the words and the plan are prepared first and shown to the owner as one list.

## Before you schedule anything

1. **Read what the account already does.** Pull the last few weeks of posts. Note the posting time, the cadence, and how each platform's caption is written. Match it. Do not replace an established voice with your own.
2. **Find the best time from data.** Most schedulers report when the account's audience is active. Use that, and say which slot you chose and why. One short per day at the same time is a sound default.
3. **Check for other work in progress.** If another person or another assistant is fixing or scheduling posts on the same account, read what they are doing and confirm there is no overlap before you add to the queue.
4. **Run the quality audit.** `reel/tools/audit_shorts.py`. Nothing below the current level goes out.
5. **Check approvals.** See "Check who is in it" in SKILL.md.

## The plan

Show the owner one table before creating a single post: date and time, the short, the speaker, and the caption for each platform. Get a yes on the table.

## Getting the video to the scheduler

A scheduler has to fetch the video file from somewhere it can reach.

- Many take a link to a file in cloud storage. The link usually has to be shared so that anyone with it can view. Changing a share setting is the owner's decision and the owner's click.
- Large video files often cannot be uploaded to cloud storage through an assistant's connection. If that is true for you, ask the owner to drop the files into a folder, then read the file links from there.
- The owner may keep files in a different account than the one your connection can see. If a folder they describe cannot be found, ask which account it is in before deciding it does not exist.
- After creating a post, confirm the scheduler shows the media as received. A timeout on one post is usually fixed by sending the same request once more.

## Per-platform habits

These are common patterns, not rules. The account's own history wins.

| Platform | Typical caption | Notes |
| --- | --- | --- |
| Instagram and Facebook | First person, a short story or reflection, one invitation at the end | Post as a reel. Often one post covers both |
| TikTok | One short declarative sentence | Needs a title as well as a caption |
| LinkedIn | Third person about the speaker, ending on a question | Fewer tags, no hard sell |
| YouTube Shorts | A plain title that states the idea | Title matters more than description |

Hashtags, if the account uses them, follow the account's existing count and style.

## Crediting the people in it

On Instagram, the person speaking can be invited as a collaborator so the post appears on their profile too, and the other people in the episode can be tagged.

- Keep each person's handle in the brand pack or the learnings file. Never guess a handle. Ask.
- Take the speaker from the cut's own record, not from a single frame. A clip can open on a listener.
- Collaborator invites and tags are usually an Instagram-only feature in a scheduler, and usually cannot be added to a post that is already live.

## Holding and replacing

- To stop a post without losing its slot, set it to draft. The date stays.
- To replace the video, hold the post, swap the media, confirm it was received, and turn it back on.
- After any change, update the manifest.

## Recording

`python3 <kit>/publish/tools/manifest.py add --file <file> --where <platforms> --at <time> --id <post id>` for every post created. Then `manifest.py list` is the queue, and the audit can tell you what has not gone out yet.

## Every platform, every time

- Put every short on every platform in the plan, YouTube Shorts included, on the same day. A scheduler set up for some platforms and not others drops the rest silently; one account went six weeks with no Shorts before anyone noticed.
- After each post time, read the scheduler's statuses and repost anything marked as an error. A disconnected account fails quietly.
- A short with a known person in it goes out as a collaboration with that person where the platform allows. On the account this kit grew up on it was the single biggest lever on reach.

## What the numbers taught one account

Yours will differ, so check them monthly.

- The first three seconds decide it. The clips that did best lost about a third of viewers there; the weakest lost more than half.
- Clips that open on a person, a room or a stake ran three to four times a typical clip. Clips that open on a principle sank.
- One picture a viewer will remember earns the save.
- A title states the person's problem or the clip's image in plain words, never a vague question.
- On teaching clips, asking for the save drew more saves than asking for a share.
