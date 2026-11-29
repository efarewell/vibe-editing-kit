# The audio podcast

Every finished long-form episode can also go out as sound. People listen in the car and at the gym, and a podcast feed reaches apps a video never will.

## How podcast distribution works

You upload to one place, a podcast host. The host publishes a feed (an RSS address). Apple Podcasts, Amazon Music, Overcast, Pocket Casts and the rest read that feed and pick up new episodes on their own, usually within hours. Spotify for Creators is a free host that also puts the show on Spotify directly.

So there are two different jobs:

- **Once per show:** create the show on the host, upload the show art, turn on the RSS feed, and submit that feed to Apple Podcasts and any other directory that needs it. The owner does this, signed in as themselves. It can take a few days for Apple to approve a new show.
- **Once per episode:** upload the MP3 with its title and description. Everything else follows from the feed.

Keep the show's details in the learnings file: the host, the show name, the feed address, the season and the next episode number.

## Show art

Square, between 1400 and 3000 pixels, JPG or PNG. Use the brand's real logo and colors from the brand pack. Symmetrical layouts hold up best at thumbnail size. The owner approves the art before the show is created.

## Making the episode file

Run this after the owner has exported the final video from their editor and said it's done. Use their export, not an earlier render, so the audio matches what they approved.

    python3 <kit>/publish/tools/podcast_audio.py master \
        --source "<their final export>" \
        --out "<Show> - Ep <N> - <Title>.mp3" \
        --title "<Title>" --show "<Show>" --artist "<Brand>" --episode <N> \
        --art "<show art>"

It pulls the sound without re-editing, levels it to -16 LUFS with true peak no higher than -1 dBFS, writes a 44.1 kHz stereo MP3 at 192 kbps with the art and tags inside, measures the result, and stops if it missed. Do not upload a file it did not pass.

Podcast apps play episodes back to back, so every episode of a show should sit at the same loudness. `podcast_audio.py check <file>` measures any earlier episode.

## Uploading an episode

In the host, with the owner signed in:

1. New episode. Attach the MP3.
2. Title and description from `copy.md`.
3. Mark it explicit if there is any swearing. Getting this wrong can get a show pulled from a directory.
4. Episode type: full. Season and episode number: the next one.
5. Go to the review screen and stop. Publish only with the owner's yes.

## The one step you may not be able to do

Choosing the file. Many assistants cannot pick a file in a browser's upload window, and a large MP3 will not pass through a chat. If that is true for you, prepare the file, say exactly where it is, and ask the owner to click the upload button and select it. Do everything else for them.

## After publishing

- Check the episode plays on the host.
- Check Apple Podcasts the next day. Feeds are read on the directory's schedule, not yours.
- Record it with `manifest.py add`.
- Tell the owner the links.
