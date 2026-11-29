#!/usr/bin/env python3
"""edl_plan_example.py - the shape of a testimonial plan. Part of the Vibe Editing Kit by Eric Farewell.

Everything here is invented: the people, the times and the file names. Copy this file to your work
folder as edl.py and replace every line with your own. Run it with WORK set and it writes edl_<cut>.json.

    WORK=<work folder> python3 edl.py
"""
from edl_engine import *

# ---------------------------------------------------------------- voice
# Source pieces in the interview file, in seconds. Every edge sits in measured silence.
# A share with two pieces has something cut out of the middle: say what, so the next editor knows.
SEG = {
    'A1': [(41.20, 47.85)],                        # Dana: why she came
    'A2': [(52.10, 55.40), (56.32, 61.05)],        # Dana: the turn. A throat clear (55.5-56.2) removed
    'B1': [(310.44, 318.90)],                      # Marcus: what the week did
    'C1': [(602.15, 607.30)],                      # Priya: the people
    'C2': [(655.00, 661.70)],                      # Priya: the invitation
}
# The caption text: what each share is meant to say, whole sentences, as spoken.
SUB = {
    'A1': "I came because I was tired of doing all of it by myself.",
    'A2': "By the second morning I'd stopped pretending. Nobody needed me to have it together.",
    'B1': "I slept. I laughed. I said the thing I'd been carrying out loud, and the room held it.",
    'C1': "These are people who show up when it's not convenient.",
    'C2': "If something in you is asking for this, listen to it.",
}

def speaker_cx(t):
    """where each speaker sits in the interview frame (0 = left edge, 1 = right), by interview time"""
    for a, b, cx in [(0, 300, .52), (300, 600, .47), (600, 900, .60)]:
        if a <= t < b: return cx
    return .5

# ---------------------------------------------------------------- footage library
# name: (file, start, usable_length, speed, crop_x, crop_y). speed under 1 is slow motion.
# start None lets the engine pick a Live Photo's steadiest window. Every entry has passed QC and been watched.
B = {
    'arrive_h':   ('C0012.MP4', 14.0, 4.5, 1.0, .5, .5),     # the group walking up the path
    'breakfast_h': ('C0031.MP4', 3.2, 3.0, 1.0, .5, .45),    # long table, morning light
    'swim_h':     ('C0044.MP4', 20.5, 6.0, 0.5, .5, .5),     # running into the water, slowed
    'circle_h':   ('IMG_2101.MOV', None, 2.4, 1.0, .5, .5),  # Live Photo: the evening circle
    'hug_h':      ('IMG_2140.MOV', None, 2.2, 1.0, .5, .4),  # Live Photo: two friends, laughing
    'sunrise_v':  ('IMG_2207.MOV', 1.0, 5.0, 1.0, .5, .5),   # vertical: sunrise over the pool
    'circle_v':   ('IMG_2102.MOV', None, 2.4, 1.0, .5, .5),
}
STILL = {
    'group': ('_edit/stills/group.png', 0.5, 0.48),          # everyone, eyes open (end card)
}
setup(SEG=SEG, SUB=SUB, B=B, STILL=STILL, GRADE='iph3', CAMGRADE='cam2', speaker_cx=speaker_cx,
      grade_of=lambda f: 'iph3' if f.startswith('IMG_') else 'cam2')

# ---------------------------------------------------------------- the long cut
# Acts: why they came, what it did, the people, the invitation.
L = Cut()
INTRO = 3.0
L.t = INTRO                                   # the establishing shot plays first
L.say('A1')                                   # first voice: she is already talking as we cut to her
L.say('A2', 0.4)                              # same speaker again, so her return starts under footage (below)
L.say('B1', 0.5)
L.say('C1', 0.5)
burst = (L.t, L.t + 4.5); L.t += 4.5          # the music breathes: a montage before the invitation
L.say('C2')
END = L.t + 0.5
TOTAL = END + 7.0                             # the end card plays over the group photo

L.broll(0, INTRO, ['arrive_h'], ['sunrise_v'])              # open on the group, never a selfie
L.open_fade = {'h': 1.5, 'v': 1.5}                          # slow fade up from black
a = L.piece_start('A2', 0) - 0.3; b = a + 2.0
L.broll(a, b, ['breakfast_h'], ['circle_v'])                # covers the same-speaker handoff
a = L.tl('B1', 'I laughed.'); b = L.tl('B1', 'I said the thing')
L.broll(a, b, ['hug_h'], ['circle_v'])                      # on the phrase it illustrates, then back to his face
L.broll(*burst, ['swim_h', 'circle_h'], ['sunrise_v'])      # video, then a Live Photo: never two Live Photos together
L.still(L.voice[-1][1] + seg_len('C2'), TOTAL, 'group')     # close on everyone, under the end card

# A short cut is a second Cut() built the same way from the strongest lines. A vertical-only story sets only='v'.
write({'long': dict(cut=L, total=TOTAL, endcard=END, intro=INTRO, cta='JOIN US')})
