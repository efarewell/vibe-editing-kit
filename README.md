# Vibe Video

By Eric Farewell. [ericfarewell.com](https://ericfarewell.com)

Four skills that let you hand an AI a folder of footage, get back a finished, reviewed video, and get it in front of people. You do the watching and the deciding. The AI does the editing, in plain language, and shows you a draft before anything is final.

| Skill | You give it | You get back |
| --- | --- | --- |
| `longform` | A multi-camera podcast recording | A proof to mark up, a trailer open, name titles, a timeline for your editor, shorts |
| `reel` | One talking-head video, or a moment from a podcast | A captioned vertical reel with a name title and end card |
| `testimonial` | Sit-down interviews plus footage from a retreat or event | Long, short and extended cuts, horizontal and vertical |
| `publish` | A finished, approved video | Titles and descriptions, the podcast episode, the video upload, and shorts on a schedule |

These came out of a month of real editing with an AI: every rule in them was learned from a note on an actual cut.

## Your first edit with Claude

If you got the starter folder from my site, unzip it and open **My First Edit**. If you already downloaded this repository, use its folder. You can skip the GitHub account.

1. Put a copy of a clip in **Footage**.
2. In the Claude desktop app, choose **Code**, then **Local** and open the whole kit folder.
3. Tell Claude, **Help me edit my video.**

The folder includes instructions Claude reads when you open it. Claude can help you gather your brand files before you install the editing tools. You’ll need your own complete brand pack to get a proof. The kit is free. Claude’s Code tab requires a paid plan. [See Claude’s desktop setup guide.](https://code.claude.com/docs/en/desktop-quickstart)

If you use another assistant that can run commands on your Mac or Linux computer, open the kit folder there and ask it to read CLAUDE.md and help you edit your video.

## What you need

- A Mac or Linux machine with `ffmpeg` and Python 3.10 or later
- An AI assistant that can run commands on that machine (Claude, ChatGPT or similar) and load a skill
- Your own brand pack: logos, fonts, colors, a splash and a short sting. The kit has no look of its own and will not render without one. See `shared/brand-pack-template/README.md`

## Set up

Start in the terminal your assistant will use. Run `python3 --version`, `ffmpeg -version` and `ffprobe -version` there. Python needs to be 3.10 or newer. The reel skill needs an FFmpeg build with libass for its captions. Windows isn't supported.

    git clone https://github.com/efarewell/vibe-editing-kit.git
    cd vibe-editing-kit
    ./setup.sh

That installs the Python packages and downloads the speech models (about 1 GB). Then build your brand pack and check it:

    python3 shared/tools/brand.py check "/path/to/your brand pack"

Replace the example path with the actual folder that holds your `brand.json`. Keep the quotation marks if the path contains spaces. If you use a separate Python environment, keep it active for the brand check and the edit.

A fresh-clone check on a Mac started with Python 3.9.6. Setup stopped because the shell couldn't find `ffmpeg`. Checking an existing pack at that point printed a Python traceback ending in `FileNotFoundError` for `ffprobe`. That error means the checker can't inspect the video files yet. In a fresh environment with Python 3.12.16 and both commands available, the same installer finished, the downloaded models took 1.6 GB on disk, and the same pack passed. This was a fresh clone and environment on an existing Mac. A clean operating system and Linux still need a full setup test.

## Start by pasting this

You don't need to read the tools. Give your assistant this, with your own folder paths:

    I want to use Vibe Video to edit a video. The kit is in <path to this folder>.
    Read README.md and shared/SPINE.md first, then the SKILL.md for the job:
    longform for a multi-camera podcast, reel for one talking-head clip,
    testimonial for interviews plus event footage, publish for getting a finished video out.
    My footage is in <path to footage>. My brand pack is in <path to brand pack>.
    Check the brand pack before anything else and tell me in plain words what is missing.
    Do every step yourself, tell me how long each stage will take, and show me a
    proof before you make anything final.

## Use

Point your assistant at the skill folder for the job and at your footage. Each skill's `SKILL.md` tells the assistant what to do, and `shared/SPINE.md` holds the method all three share. Start a copy of `shared/LEARNINGS-template.md` for each skill. The assistant reads it first every session and adds to it every time you give a note, which is how the kit learns your taste.

## Editors

The long-form skill writes one cut as a timeline for Final Cut Pro, Premiere Pro and DaVinci Resolve. CapCut does not import timelines from other tools, so CapCut users work from the rendered episode and shorts.

| Editor | File written | Status |
| --- | --- | --- |
| Final Cut Pro | `.fcpxml` (version 1.10) | Used on real episodes |
| Premiere Pro | `.xml` (Final Cut Pro 7 XML) | Validated as a file. Not yet opened in Premiere |
| DaVinci Resolve | `.fcpxml` (version 1.9) | Validated as a file. Not yet opened in Resolve |

If Resolve refuses the `.fcpxml`, import the Premiere `.xml` instead. Resolve reads both.

## What is not in version one

- B-roll in reels and long-form episodes
- Travel videos without sit-down interviews
- Posting on its own. The publish skill prepares everything and stops at the last click; you say yes

If setup stops or a cut comes back wrong, [report it on the Issues page](https://github.com/efarewell/vibe-editing-kit/issues). Include the step you reached and what happened.

## Credit and license

Created by Eric Farewell. [ericfarewell.com](https://ericfarewell.com)

- **The tools** (every script, `setup.sh`, and the JSON files) are under the MIT License. See `LICENSE`. Keep the copyright notice with any copy.
- **The written skills** (every `.md` file: the skills, references, the spine and the templates) are under Creative Commons Attribution 4.0 International. See `LICENSE-CC-BY-4.0.txt`. You may share and adapt them, including commercially, as long as you credit Eric Farewell, link to this repository, and say if you changed anything.

Speech models, fonts, logos and music are not part of this repository and carry their own licenses.
