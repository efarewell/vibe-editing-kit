# Your brand pack

The kit has no look of its own. Every title, caption, splash and end card comes from this folder, and nothing renders until it is complete. Copy this folder, rename it for your brand, and fill it in. The better the assets you put here, the better every video looks.

Check your work at any time:

    python3 shared/tools/brand.py check <your brand pack folder>

It prints a plain list of what is missing, or "Brand pack complete."

## What you need to supply

| What | Where it goes | Requirements |
| --- | --- | --- |
| Logo for light backgrounds | `logo/` | PNG with a transparent background, at least 1000 pixels wide |
| Logo for dark backgrounds | `logo/` | The white or light version, same requirements. Most footage is dark, so this one is used most |
| Brand splash | `splash/` | A 3 to 8 second animated logo with sound, 1920x1080 or larger. Plays after the trailer |
| Short sting | `splash/` | A 1.5 to 4 second logo hit, a different clip from the splash. Plays after the host intro |
| Fonts | `fonts/` | The actual .ttf or .otf files for captions, headings and body text |
| Three colors | `brand.json` | Background, text and one accent, as hex values |
| Web address | `brand.json` | Shown on end cards |
| End card lines | `brand.json` | Up to three short lines, or an empty list for logo and address only |
| People and roles | `brand.json` | Every on-camera person's full name and the role shown under it |

## Filling in brand.json

- **name** and **url**: your brand as it should read on screen.
- **colors**: `background`, `text`, `accent`. The accent lights the spoken word in captions and draws the rule on name titles.
- **fonts**: paths to the files in `fonts/`. `caption_family` is the caption font's name as your computer shows it, for example "Poppins Bold".
- **logo**, **logo_dark**, **splash**, **sting**: paths to your files.
- **end_card**: `lines`, `url`, and optionally `bg`, `logo` and `url_color`.
- **titles**: full name and role for each person, for example `"Jordan Reyes": "Host"`.
- **logo_words**: when a speaker says one of these, a reel shows the logo.
- **emphasis**: words worth the accent color in testimonial captions.
- **handles** (optional): each person's social handle, for credits and collaborator invites, for example `"Jordan Reyes": "jordanreyes"`. Never guess one.
- **pronunciations**: unusual names the caption aligner does not know, spelled in CMU phones.

## No splash yet?

Make one before you edit an episode with a trailer or intro. A designer, a motion template or any animation app will do. The kit will not invent a logo animation for you, because a generic one makes the whole episode look generic.

Fonts, music and logos carry their own licenses. Only put files here that you have the right to use.
