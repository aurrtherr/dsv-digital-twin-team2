"""The tour animations: one timeline per name. Frame 0 is the neutral standing pose, the last frame the held pose."""
from __future__ import annotations

import math

from pal import PAL, clipboard, lerp, pal, seg

FPS = 15


def welcome_wave(theme, f):
    # drives in from the right (frames 0-16), settles, raises the fork and waves twice, holds
    drive = seg(f, 0, 16)
    x = lerp(55, 0, drive)
    bob = -1.5 * abs(math.sin(f * 1.4)) if f < 16 else 0
    p = dict(x=x, y=bob, eye_dx=-3 * (1 - seg(f, 14, 20)))
    if f >= 18:
        up = seg(f, 18, 25)
        p.update(fork_y=lerp(0, -58, up), fork_rot=lerp(0, -10, up), eyes='happy', mouth='big', eye_dx=0)
    if 25 <= f < 39:
        w = math.sin(2 * math.pi * (f - 25) / 7)            # two waves, 7 frames each
        p.update(fork_rot=-10 + 16 * w, antenna=4 * w)
    if f >= 39:
        down = seg(f, 39, 44)
        p.update(fork_y=lerp(-58, -30, down), fork_rot=lerp(-10, -6, down))
    return pal(theme, p)


def point(direction):
    m = 1 if direction == 'right' else -1

    def fn(theme, f):
        # turns towards the side (lean + look), points with the whole fork, two small bounces, holds
        turn, reach = seg(f, 0, 6), seg(f, 3, 11)
        p = dict(mirror=1 if m == 1 else 1 - 2 * turn, tilt=4 * turn,   # the left version turns round from the standing pose
                eye_dx=4 * turn, fork_y=-36 * reach, fork_rot=-6 * reach)
        if 11 <= f < 23:
            b = abs(math.sin(math.pi * (f - 11) / 6))       # two bounces, 6 frames each
            p.update(y=-4 * b, fork_rot=-6 - 5 * b, mouth='big')
        if f >= 23:
            p.update(mouth='big')
        return pal(theme, p)
    return fn


def predict_forecast(theme, f):
    # lifts the clipboard to read it, the dotted projection draws forward, nods twice, holds
    c = PAL[theme]
    up = seg(f, 0, 10)
    reveal = min(1.0, max(0.0, (f - 12) / 18))
    p = dict(fork_y=-34 * up, eye_dx=4 * up, eye_dy=-3 * up, prop=clipboard(c, reveal), prop_in=seg(f, 0, 5))
    if 31 <= f < 43:
        p.update(tilt=3 * math.sin(2 * math.pi * (f - 31) / 6), eyes='happy', mouth='big')   # two nods
    if f >= 43:
        p.update(eyes='happy', mouth='big')
    return pal(theme, p)


# name: (function, frames, plays, what it is for)
ANIMS = {
    'welcome_wave': (welcome_wave, 45, 1, 'Tour guide, all roles: welcome card. Drives in from the right, stops and waves twice.'),
    'point_left': (point('left'), 27, 1, 'Tour guide, all roles: generic step pointer, speech bubble on the left. Points with the fork, two small bounces.'),
    'point_right': (point('right'), 27, 1, 'Tour guide, all roles: generic step pointer, speech bubble on the right. Points with the fork, two small bounces.'),
    'predict_forecast': (predict_forecast, 45, 1, 'Tour guide, all roles: step 3, Predict. Reads a clipboard chart; a dotted projection draws forward; nods.'),
}

# ---------------------------------------------------------------- all 26, in tour order
from anims2 import EXTRA  # noqa: E402

ORDER = ['welcome_wave', 'point_left', 'point_right', 'point_up', 'point_down', 'see_binoculars', 'diagnose_magnifier',
         'predict_forecast', 'recommend_checklist', 'rest_signpost', 'finish_celebrate', 'skip_bye', 'idle_wait',
         'tasks_handoff', 'trace_follow', 'replay_rewind', 'trends_calendar', 'whatif_stack', 'display_tv', 'assistant_chat',
         'settings_dial', 'role_inbound', 'role_outbound', 'role_planner', 'role_manager', 'role_dataowner']
ANIMS = {k: (ANIMS | EXTRA)[k] for k in ORDER}
