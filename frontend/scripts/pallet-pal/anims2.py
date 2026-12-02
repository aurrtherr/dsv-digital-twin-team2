"""Timelines 4-7 and 9-26. Same rules: frame 0 = neutral standing pose, last frame = held pose, 1.5-3 s at 15 fps."""
from __future__ import annotations

import math

import props as P
from pal import PAL, lerp, pal, seg


def wob(f, f0, period, n):
    """n full sine waves starting at f0 (0 outside)."""
    if f < f0 or f >= f0 + period * n:
        return 0.0
    return math.sin(2 * math.pi * (f - f0) / period)


def bump(f, f0, f1):
    """One hop 0 -> 1 -> 0 over [f0, f1]."""
    if f < f0 or f > f1:
        return 0.0
    return math.sin(math.pi * (f - f0) / (f1 - f0))


def point_up(theme, f):
    r = seg(f, 2, 11)
    p = dict(eye_dy=-4 * seg(f, 0, 6), fork_y=-66 * r, fork_rot=-28 * r, antenna=-4 * r)
    if 11 <= f < 23:
        b = abs(math.sin(math.pi * (f - 11) / 6))
        p.update(y=-4 * b, fork_rot=-28 - 5 * b, mouth='big')
    if f >= 23:
        p.update(mouth='big')
    return pal(theme, p)


def point_down(theme, f):
    r = seg(f, 2, 11)
    p = dict(tilt=5 * seg(f, 0, 6), eye_dy=4 * seg(f, 0, 6), eye_dx=3 * seg(f, 0, 6), fork_y=-20 * r, fork_rot=24 * r)
    if 11 <= f < 23:
        b = abs(math.sin(math.pi * (f - 11) / 6))
        p.update(y=-4 * b, fork_rot=24 + 5 * b, mouth='big')
    if f >= 23:
        p.update(mouth='big')
    return pal(theme, p)


def see_binoculars(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    scan = seg(f, 10, 30)
    dx = lerp(-4, 4, scan) if f >= 10 else -4 * seg(f, 4, 10)
    p = dict(prop_in=seg(f, 0, 5), fork_y=-26 * up, prop=P.binoculars(c), eye_dx=dx, tilt=lerp(-3, 3, scan) * (1 if f >= 10 else 0), mouth='flat' if f < 31 else 'smile')
    if f >= 31:
        p.update(tilt=3 * (1 - seg(f, 31, 35)), eye_dx=4 * (1 - seg(f, 31, 35)), mouth='big', eyes='happy')
    return pal(theme, p)


def diagnose_magnifier(theme, f):
    c = PAL[theme]
    lean = seg(f, 0, 9)
    p = dict(prop_in=seg(f, 0, 5), fork_y=-30 * lean, prop=P.magnifier(c), tilt=6 * lean, eye_dx=4 * lean, eye_dy=-2 * lean, mouth='flat')
    if f >= 12:
        p.update(eyes='wide', mouth='o')                 # "eyebrows up"
    if f >= 20:
        h = bump(f, 20, 28)                              # small "aha" hop
        p.update(y=-10 * h, tilt=6 * (1 - seg(f, 20, 26)), eyes='happy', mouth='big', antenna=-8 * h)
    return pal(theme, p)


def recommend_checklist(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    ticks = max(0.0, (f - 9) / 6)                        # three ticks, 6 frames each
    p = dict(prop_in=seg(f, 0, 5), fork_y=-30 * up, prop=P.checklist(c, min(3.0, ticks)), eye_dx=4 * up, eye_dy=-2 * up)
    if f >= 28:                                          # "thumbs up": a quick lift of the fork, happy face
        th = seg(f, 28, 33)
        p.update(fork_y=-30 - 16 * th, fork_rot=-8 * th, eyes='happy', mouth='big', eye_dx=0, eye_dy=0, y=-5 * bump(f, 30, 38))
    return pal(theme, p)


def rest_signpost(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    hl = -1 if f < 10 else min(2, (f - 10) // 10)
    looks = [(-4, -4), (4, -1), (4, 3)]
    ex, ey = looks[hl] if hl >= 0 else (0, 0)
    p = dict(prop_in=seg(f, 0, 5), fork_y=-22 * up, prop=P.signpost(c, hl if f < 40 else -1), eye_dx=ex, eye_dy=ey,
             tilt=(-3, 2, 4)[hl] if hl >= 0 else 0, antenna=(-6, 4, 6)[hl] if hl >= 0 else 0)
    if f >= 40:
        p.update(eyes='happy', mouth='big', eye_dx=0, eye_dy=0, tilt=0, antenna=0)
    return pal(theme, p)


def finish_celebrate(theme, f):
    c = PAL[theme]
    h = bump(f, 3, 13)
    p = dict(y=-16 * h, fork_y=-40 * seg(f, 2, 8), fork_rot=-12 * seg(f, 2, 8), antenna=6 * h,
             eyes='happy' if f >= 3 else 'open', mouth='big' if f >= 3 else 'smile',
             world=P.confetti(c, (f - 8) / 19))
    if f >= 26:
        p.update(fork_y=lerp(-40, -24, seg(f, 26, 29)))
    return pal(theme, p)


def skip_bye(theme, f):
    dip = bump(f, 0, 9)                                  # tips its "cap": the antenna dips forward and back
    p = dict(antenna=28 * dip, tilt=4 * dip, eyes='happy' if 2 <= f else 'open', mouth='big' if f >= 2 else 'smile')
    if 9 <= f < 23:
        up = seg(f, 9, 13)
        p.update(fork_y=-50 * up, fork_rot=-10 + 14 * wob(f, 13, 5, 2))
    if f >= 23:
        side = seg(f, 23, 35)
        p.update(x=-34 * side, fork_y=lerp(-50, 0, seg(f, 23, 28)), y=-1.5 * abs(math.sin(f * 1.4)) * (1 if f < 35 else 0), eyes='open', mouth='smile')
    return pal(theme, p)


def idle_wait(theme, f):
    br = math.sin(2 * math.pi * f / 24)                  # one slow breath over the loop
    p = dict(y=-1.2 * max(0, br), tilt=0.6 * br, antenna=1.5 * br)
    if 13 <= f <= 15:
        p.update(eyes='blink')
    return pal(theme, p)


def tasks_handoff(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    give = seg(f, 10, 20)
    p = dict(prop_in=seg(f, 0, 5), fork_y=-26 * up, fork_rot=10 * give, tilt=5 * give, eye_dx=4 * up)
    bx = lerp(0, 46, seg(f, 14, 24))                     # the box slides off to someone on the right
    if f < 24:
        p['prop'] = P.box(c, 132 + bx, 94)
    if f >= 22:
        p.update(fork_rot=10 * (1 - seg(f, 22, 28)), tilt=5 * (1 - seg(f, 22, 28)), eyes='happy', mouth='big')
        p['world'] = P.tick(c, 150, 26, 9, seg(f, 24, 31))
    return pal(theme, p)


def trace_follow(theme, f):
    c = PAL[theme]
    t = seg(f, 6, 34)
    bx = lerp(34, 160, t)
    trail = (f'<path d="M34 22 H{bx}" stroke="{c["line"]}" stroke-width="2.5" stroke-linecap="round" stroke-dasharray="0.1 5"/>' if t > 0 else '')
    scene = P.conveyor(c, 26, 182, 30) + trail + P.box(c, bx - 9, 8, 18, 14, tape=True)
    p = dict(scene_in=seg(f, 0, 5), world=scene, eye_dx=lerp(-4, 4, t), eye_dy=-4, x=lerp(0, 10, t), y=-1.2 * abs(math.sin(f * 1.3)) * (1 if 6 < f < 34 else 0))
    if f >= 36:
        p.update(eyes='happy', mouth='big', eye_dx=0, eye_dy=-2)
    return pal(theme, p)


def replay_rewind(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    ang = lerp(0, -360, seg(f, 8, 30))                   # one turn backwards
    p = dict(prop_in=seg(f, 0, 5), fork_y=-26 * up, prop=P.clock(c, ang), eye_dx=4 * up, eye_dy=-3 * up, tilt=2 * wob(f, 8, 11, 2), mouth='flat')
    if f >= 30:
        p.update(eyes='happy', mouth='big', tilt=0)
    return pal(theme, p)


def trends_calendar(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    flip = min(2.0, max(0.0, (f - 8) / 7))               # two pages, 7 frames each
    line = seg(f, 22, 32)
    p = dict(prop_in=seg(f, 0, 5), fork_y=-30 * up, prop=P.calendar(c, flip, line), eye_dx=4 * up, eye_dy=-2 * up)
    if f >= 32:                                          # points at the rising line: fork tips up, small bounce
        k = seg(f, 32, 37)
        p.update(fork_rot=-8 * k, y=-4 * bump(f, 34, 41), eyes='happy', mouth='big')
    return pal(theme, p)


def whatif_stack(theme, f):
    c = PAL[theme]
    n = 0 if f < 4 else min(3, 1 + (f - 4) // 7)         # boxes land at frames 4, 11, 18
    drop = lambda k, f0: lerp(-40, 0, seg(f, f0, f0 + 5))
    stack = ''.join(P.box(c, 134, 94 - 26 * k + (drop(k, 4 + 7 * k) if f < 9 + 7 * k else 0), 34, 26) for k in range(n))
    heads = ''.join(P.head_icon(c, 40 + 20 * k, 20, seg(f, 27 + 4 * k, 31 + 4 * k)) for k in range(3))
    p = dict(prop=stack, world=heads, eye_dx=lerp(3, -3, seg(f, 24, 28)), eye_dy=-3 * seg(f, 24, 28),
             tilt=2 * bump(f, 28, 32) + 2 * bump(f, 32, 36) + 2 * bump(f, 36, 40))
    if f >= 40:
        p.update(eyes='happy', mouth='big', eye_dx=0, eye_dy=0)
    return pal(theme, p)


def display_tv(theme, f):
    c = PAL[theme]
    back = seg(f, 0, 10)
    show = seg(f, 6, 16)
    p = dict(scene_in=seg(f, 0, 5), back=P.screen_wall(c, 100, -2, show), x=-18 * back, y=-1.2 * abs(math.sin(f * 1.3)) * (1 if f < 10 else 0),
             eye_dx=4 * back, eye_dy=-4 * back)
    if f >= 12:
        g = seg(f, 12, 20)
        p.update(fork_y=-60 * g, fork_rot=-22 * g, mouth='big')
    if f >= 22:
        p.update(fork_rot=-22 - 4 * wob(f, 22, 6, 1), eyes='happy')
    return pal(theme, p)


def assistant_chat(theme, f):
    c = PAL[theme]
    pop = seg(f, 0, 6)
    scene = ''
    if f >= 2:
        s = 0.5 + 0.5 * pop
        inner = ''
        if f < 24:                                       # typing dots: each rises gently in turn (no flashing)
            for k in range(3):
                ph = (f - 6 - 3 * k) / 9
                dy = -3 * max(0, math.sin(math.pi * ph)) if 0 <= ph <= 1 or ph > 1 else 0
                dy = -3 * max(0.0, math.sin(math.pi * ((f - 6 - 3 * k) % 9) / 9)) if f >= 6 + 3 * k else 0
                inner += f'<circle cx="{112 + 10 * k}" cy="{22 + dy}" r="3" fill="{c["ink"]}" opacity=".7"/>'
        else:
            inner = P.bulb(c, 122, 22, seg(f, 24, 30))
        scene = f'<g transform="translate(96 4) scale({s}) translate(-96 -4)">{P.bubble(c, 96, 4, 52, 34, tail_x=96)}{inner}</g>'
    p = dict(world=scene, eye_dx=3, eye_dy=-3, antenna=-4 * pop)
    if f >= 24:
        p.update(eyes='happy', mouth='big', y=-5 * bump(f, 26, 34))
    return pal(theme, p)


def settings_dial(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    ang = -60 + 120 * seg(f, 9, 16) - 60 * seg(f, 18, 24)
    if f < 9:
        ang = -60
    p = dict(prop_in=seg(f, 0, 5), fork_y=-26 * up, prop=P.dial(c, ang), eye_dx=4 * up, eye_dy=-2 * up, tilt=2 * bump(f, 9, 16) - 2 * bump(f, 18, 24), mouth='flat')
    if f >= 25:
        p.update(eyes='happy', mouth='big')
    return pal(theme, p)


# ---------------------------------------------------------------- role welcomes
def role_inbound(theme, f):
    c = PAL[theme]
    tx = lerp(200, 140, seg(f, 0, 14))                   # the truck backs in from the right
    p = dict(scene_in=seg(f, 0, 5), back=P.truck_rear(c, tx), mirror=1)
    if f < 16:                                           # waves it in with the fork
        p.update(fork_y=-50 * seg(f, 0, 4), fork_rot=(-6 + 12 * wob(f, 2, 6, 2)) * seg(f, 0, 4), eye_dx=4 * seg(f, 0, 4))
    else:                                                # lowers, lifts the pallet off the truck, raises it
        k = seg(f, 16, 22)
        lift = seg(f, 26, 36)
        p.update(fork_y=lerp(-50, 4, k) - 34 * lift, eye_dx=4, eye_dy=-2 * lift)
        if f >= 22:
            p['prop'] = P.pallet(c, 130, 110) + P.box(c, 134, 82)
    if f >= 37:
        p.update(eyes='happy', mouth='big')
    return pal(theme, p)


def role_outbound(theme, f):
    c = PAL[theme]
    drive = seg(f, 26, 40)
    tx = 140 + 90 * drive * drive                        # the truck drives off to the right
    p = dict(prop_in=seg(f, 0, 5), scene_in=seg(f, 0, 5), back=P.truck_rear(c, tx), eye_dx=4)
    if f < 20:
        k = seg(f, 0, 10)
        p.update(fork_y=-34 * k, fork_rot=8 * seg(f, 10, 16))
        bx = lerp(0, 22, seg(f, 12, 20))
        p['prop'] = P.box(c, 132 + bx, 94)               # loads the parcel into the truck
    else:
        p.update(fork_y=lerp(-34, -50, seg(f, 22, 26)), fork_rot=-6 + 12 * wob(f, 26, 6, 2))
        p['back'] = P.truck_rear(c, tx) + (P.box(c, tx + 12, 100, 30, 22) if tx < 200 else '')
    if f >= 26:
        p.update(eyes='happy', mouth='big')
    if f >= 40:
        p.update(fork_y=lerp(-50, -24, seg(f, 40, 44)), fork_rot=-6)
    return pal(theme, p)


def role_planner(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    prog = seg(f, 8, 24)
    pen_x = 135 + 34 * ((prog * 3) % 1) if f < 24 else 165
    pen_y = 72 + 12 * min(2, int(prog * 3))
    clip = P.blank_clipboard(c) + P.writing(c, 128, 56, prog) + (P.pen(c, pen_x, pen_y) if 8 <= f < 25 else '')
    rows = ''
    for k in range(6):                                   # boxes line up in two rows of three
        s = seg(f, 26 + 2 * k, 29 + 2 * k)
        if s > 0:
            x, y = 34 + (k % 3) * 24, 6 + (k // 3) * 18
            rows += f'<g transform="translate({x + 9} {y + 7}) scale({s}) translate({-x - 9} {-y - 7})">{P.box(c, x, y, 18, 14)}</g>'
    p = dict(prop_in=seg(f, 0, 5), fork_y=-30 * up, prop=clip, world=rows, eye_dx=4 * up if f < 25 else -3, eye_dy=-2 * up if f < 25 else -4, mouth='flat' if f < 25 else 'smile')
    if f >= 39:
        p.update(eyes='happy', mouth='big', eye_dx=0, eye_dy=-2)
    return pal(theme, p)


def role_manager(theme, f):
    c = PAL[theme]
    on = seg(f, 0, 10)
    hs = f'<g transform="translate(0 {-40 * (1 - on)})" opacity="{min(1, on * 2)}">{P.headset(c)}</g>' if f >= 1 else ''
    show = seg(f, 12, 22)
    p = dict(scene_in=seg(f, 0, 5), front=hs, world=P.board(c, 100, -2, show), eye_dx=4 * seg(f, 10, 14), eye_dy=-4 * seg(f, 10, 14),
             tilt=3 * wob(f, 26, 6, 2))
    if f >= 26:
        p.update(eyes='happy', mouth='big')
    return pal(theme, p)


def role_dataowner(theme, f):
    c = PAL[theme]
    up = seg(f, 0, 8)
    mx = lerp(128, 160, seg(f, 8, 22))                   # the magnifier passes over the label
    p = dict(prop_in=seg(f, 0, 5), fork_y=-24 * up, prop=P.box(c, 130, 88, 40, 34, label=True), eye_dx=4 * up, eye_dy=-2 * up, mouth='flat')
    if 6 <= f < 24:
        p['world'] = P.magnifier(c, mx - 6, 96 - 24 * up + 13, 11, -30)
    if f >= 12:
        p.update(eyes='wide')
    if f >= 24:                                          # sticks on a tick label
        p['prop'] = P.box(c, 130, 88, 40, 34, label=True) + P.tick_label(c, 160, 96, seg(f, 24, 30))
        p.update(eyes='happy', mouth='big', y=-4 * bump(f, 30, 38))
    return pal(theme, p)


EXTRA = {
    'point_up': (point_up, 27, 1, 'Tour guide, all roles: generic step pointer, target above. Raises the fork high, two small bounces.'),
    'point_down': (point_down, 27, 1, 'Tour guide, all roles: generic step pointer, target below. Tips the fork down, two small bounces.'),
    'see_binoculars': (see_binoculars, 36, 1, 'Tour guide, all roles: step 1, See. Raises binoculars and scans from left to right.'),
    'diagnose_magnifier': (diagnose_magnifier, 36, 1, 'Tour guide, all roles: step 2, Diagnose. Leans in with a magnifying glass, eyes widen, small "aha" hop.'),
    'recommend_checklist': (recommend_checklist, 42, 1, 'Tour guide, all roles: step 4, Recommend. Ticks a checklist, then a quick fork lift (thumbs up).'),
    'rest_signpost': (rest_signpost, 44, 1, 'Tour guide, all roles: "Where to find the rest". A signpost with three arrows; looks at each in turn.'),
    'finish_celebrate': (finish_celebrate, 30, 1, 'Tour guide, all roles: tour done. Jumps once; a small confetti burst (no flashing) falls and fades.'),
    'skip_bye': (skip_bye, 36, 1, 'Tour guide, all roles: tour skipped. Dips its antenna (tips its cap), waves and rolls aside.'),
    'idle_wait': (idle_wait, 24, 2, 'Tour guide, all roles: waiting for the person. Breathes and blinks once; starts and ends on the standing pose.'),
    'tasks_handoff': (tasks_handoff, 33, 1, 'Full tour: Tasks. Hands a box to someone off-screen; a tick appears.'),
    'trace_follow': (trace_follow, 42, 1, 'Full tour: Milkrun trace. Follows a box along a conveyor on a dotted path.'),
    'replay_rewind': (replay_rewind, 36, 1, 'Full tour: Replay the week. Turns a big clock hand backwards one full turn.'),
    'trends_calendar': (trends_calendar, 42, 1, 'Full tour: Trends. Flips two calendar pages, a rising line draws, points at it.'),
    'whatif_stack': (whatif_stack, 44, 1, 'Full tour: What-if. Three boxes land on the stack, then three people appear and it nods at each.'),
    'display_tv': (display_tv, 33, 1, 'Full tour: Display mode. Rolls back and gestures at a large wall screen.'),
    'assistant_chat': (assistant_chat, 39, 1, 'Full tour: Ask Dymos. A speech bubble with typing dots, then a light bulb.'),
    'settings_dial': (settings_dial, 33, 1, 'Full tour: Settings. Turns a large dial up, then back a little.'),
    'role_inbound': (role_inbound, 45, 1, 'Role welcome, inbound supervisor. Waves a truck into the dock and lifts a pallet off it.'),
    'role_outbound': (role_outbound, 45, 1, 'Role welcome, outbound supervisor. Loads a parcel onto a truck; the truck drives off.'),
    'role_planner': (role_planner, 45, 1, 'Role welcome, planner. Writes on a clipboard, then boxes line up in two rows.'),
    'role_manager': (role_manager, 40, 1, 'Role welcome, operations manager. Puts on a headset, looks at a team board, nods.'),
    'role_dataowner': (role_dataowner, 42, 1, 'Role welcome, data owner. Checks a box label with a magnifying glass and sticks on a tick label.'),
}
