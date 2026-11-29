# The full episode on a video host

This is guidance from general practice. It has not yet been run end to end with this kit, so treat the steps as a checklist to confirm against the host's own screens.

## What to prepare

- **The file.** The owner's final export from their editor.
- **Title.** From `copy.md`. The same idea as the audio episode's title, written for someone scrolling a list of thumbnails.
- **Description.** From `copy.md`, with chapters.
- **Thumbnail.** A real frame from the episode, usually the wide or a strong close-up, with the brand's real logo from the brand pack. Never a generated approximation of the logo or of a person. The owner chooses the frame.
- **Captions.** The full episode carries no burned-in captions. Either let the host caption it automatically, or upload a caption file: `longform.py captions` writes an `.srt` that matches the tool's cut, including the open. If the owner trimmed in their editor afterwards, the times will be off; make the file again from the final cut or use the host's automatic captions. Read the transcript's names and brand words before uploading it, because a wrong name in a caption is public.

## Chapters

Chapters help people find the part they came for, and hosts show them in search.

- Read the transcript with `script` and mark where the subject turns. Six to twelve chapters for a 40 minute episode.
- Times are times in the finished video, so they include the open. The first chapter starts at 0:00.
- Name each chapter by what is said in it, in a few plain words. No teasing.
- Put them in the description, one per line, time first.

## Settings to confirm with the owner

Visibility (public, unlisted or scheduled), audience setting, playlist, and whether comments are open. Stop before the final publish button.

## After publishing

Add the video's link to the audio episode's description if the owner wants the two to point at each other, and record it with `manifest.py add`.
