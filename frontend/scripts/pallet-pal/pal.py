"""Pallet Pal, the Dymos mascot, as a posable model for the tour animations.

Every shape, colour and line weight is copied from frontend/src/assets/brand/mascot/pallet-pal-*-{light,dark}.svg
(200 x 200 source units). The same scale and ground line are used in every frame of every file, so swapping files
never makes the character jump. The fork on the mast is the "arm" (it raises, tilts and reaches); nothing is added.
"""
from __future__ import annotations

import math

W = H = 480
S = 2.3                    # source units -> px (body 34..176 wide = 327 px)
GROUND = 432               # px: bottom of the wheels (10% margin)
CX = 240                   # px: centre of the character (source x 105)
SRC_CX, SRC_GROUND = 105, 163

# Colours from the mascot SVGs (light / dark versions) and tokens.css
PAL = {
    'light': dict(ink='#27364C', body='#004AAD', screen='#DCE6F7', face='#27364C', hub='#FFFFFF', gold='#FFD23F',
                  box='#3F6FC0', paper='#FFFFFF', paper_line='#27364C', soft='#DCE6F7', line='#004AAD', ok='#166A4C',
                  bg='#FBFBF8'),
    'dark': dict(ink='#EEF2F8', body='#8DB0F0', screen='#16233A', face='#EEF2F8', hub='#0E1726', gold='#FFD23F',
                 box='#8DB0F0', paper='#16233A', paper_line='#EEF2F8', soft='#1B3A6B', line='#7FB0FF', ok='#6FD3A6',
                 bg='#0E1726'),
}


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):            # ease in-out
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def seg(f, f0, f1):
    """0..1 progress of frame f through [f0, f1], eased."""
    return ease((f - f0) / max(1, f1 - f0))


def eyes(c, kind, dx=0, dy=0):
    x1, x2, y = 68 + dx, 92 + dx, 103 + dy
    if kind == 'open':
        return f'<circle cx="{x1}" cy="{y}" r="5.5" fill="{c["face"]}"/><circle cx="{x2}" cy="{y}" r="5.5" fill="{c["face"]}"/>'
    if kind == 'blink':
        return ''.join(f'<path d="M{x - 5.5} {y} H{x + 5.5}" stroke="{c["face"]}" stroke-width="3.5" stroke-linecap="round"/>' for x in (x1, x2))
    if kind == 'happy':     # the carry pose's arcs
        return ''.join(f'<path d="M{x - 6} {y + 3} Q{x} {y - 8} {x + 6} {y + 3}" fill="none" stroke="{c["face"]}" stroke-width="4" stroke-linecap="round"/>'
                       for x in (x1, x2))
    if kind == 'wide':      # "eyebrows up": larger eyes with a small lid line above
        return ''.join(f'<circle cx="{x}" cy="{y}" r="6.5" fill="{c["face"]}"/><path d="M{x - 6} {y - 11} Q{x} {y - 15} {x + 6} {y - 11}" fill="none" '
                       f'stroke="{c["face"]}" stroke-width="3" stroke-linecap="round"/>' for x in (x1, x2))
    raise ValueError(kind)


def mouth(c, kind, dx=0):
    if kind == 'smile':
        return f'<path d="M{72 + dx} 114 Q{80 + dx} 119 {88 + dx} 114" fill="none" stroke="{c["face"]}" stroke-width="3.5" stroke-linecap="round"/>'
    if kind == 'big':
        return f'<path d="M{70 + dx} 112 Q{80 + dx} 122 {90 + dx} 112" fill="none" stroke="{c["face"]}" stroke-width="3.5" stroke-linecap="round"/>'
    if kind == 'flat':
        return f'<path d="M{74 + dx} 115 H{86 + dx}" fill="none" stroke="{c["face"]}" stroke-width="3.5" stroke-linecap="round"/>'
    if kind == 'o':
        return f'<circle cx="{80 + dx}" cy="115" r="3.5" fill="none" stroke="{c["face"]}" stroke-width="3"/>'
    raise ValueError(kind)


def pal(theme: str, p: dict) -> str:
    """One frame of Pallet Pal. p (all optional):
    x, y      offset in source units (y < 0 = up; used for bounces and driving in)
    mirror    1 faces right (the drawings), -1 faces left; values between squash for a turn
    fork_y    fork height on the mast (0 = resting, negative = raised; -70 is the top)
    fork_rot  fork tilt in degrees around its joint on the mast (negative = tip up)
    fork_x    reach (source units, forward)
    eyes, eye_dx, eye_dy, mouth, mouth_dx
    tilt      body lean in degrees around the wheel line (positive = forward / towards the fork)
    antenna   antenna tilt in degrees around its base
    prop      svg drawn in the fork's coordinates (moves and tilts with the fork)
    front     svg drawn on the character, in its source units (moves and mirrors with it)
    back, world  svg drawn behind / in front of the character, in fixed source units (the scene; does not move with it)
    """
    c = PAL[theme]
    fy, fr, fx = p.get('fork_y', 0), p.get('fork_rot', 0), p.get('fork_x', 0)
    # props and scene items fade in (prop_in / scene_in 0..1), so frame 0 is always the plain standing pose
    pin, sin_ = p.get('prop_in', 1), p.get('scene_in', 1)
    if pin < 1:
        p['prop'] = '' if pin <= 0 else (f'<g opacity="{pin:.2f}" transform="translate(150 122) scale({0.6 + 0.4 * pin:.3f}) translate(-150 -122)">'
                                         f'{p.get("prop", "")}</g>')
    for k in ('world', 'back'):
        if sin_ < 1 and p.get(k):
            p[k] = '' if sin_ <= 0 else f'<g opacity="{sin_:.2f}">{p[k]}</g>'
    jx, jy = 129, 138 + fy
    fork = (f'<g transform="translate({fx} {fy}) rotate({fr} {jx - fx} {jy - fy})">'
            f'<rect x="124" y="134" width="52" height="9" rx="4" fill="{c["gold"]}"/>'
            f'<rect x="124" y="122" width="44" height="7" rx="3" fill="{c["gold"]}"/>{p.get("prop", "")}</g>')
    ant = p.get('antenna', 0)
    antenna = (f'<g transform="rotate({ant} 80 72)"><line x1="80" y1="72" x2="80" y2="52" stroke="{c["ink"]}" stroke-width="4" stroke-linecap="round"/>'
               f'<circle cx="80" cy="48" r="6" fill="{c["gold"]}"/></g>')
    face = eyes(c, p.get('eyes', 'open'), p.get('eye_dx', 0), p.get('eye_dy', 0)) + mouth(c, p.get('mouth', 'smile'), p.get('mouth_dx', 0))
    body = (f'<rect x="34" y="72" width="92" height="70" rx="16" fill="{c["body"]}"/>'
            f'<rect x="46" y="84" width="68" height="38" rx="11" fill="{c["screen"]}"/>{face}')
    wheels = ''.join(f'<circle cx="{x}" cy="150" r="13" fill="{c["ink"]}"/><circle cx="{x}" cy="150" r="5" fill="{c["hub"]}"/>' for x in (60, 106))
    mast = f'<rect x="124" y="50" width="10" height="100" rx="4" fill="{c["ink"]}"/>'
    tilt = p.get('tilt', 0)
    upper = f'<g transform="rotate({tilt} 80 150)">{mast}{fork}{body}{antenna}</g>'
    m = p.get('mirror', 1)
    inner = f'{upper}{wheels}{p.get("front", "")}'
    char = f'<g transform="translate({SRC_CX} 0) scale({m} 1) translate({-SRC_CX} 0)">{inner}</g>'
    x, y = p.get('x', 0), p.get('y', 0)
    world = (f'<g transform="translate({CX} {GROUND}) scale({S}) translate({-SRC_CX} {-SRC_GROUND})">{p.get("back", "")}</g>'
             f'<g transform="translate({CX} {GROUND}) scale({S}) translate({-SRC_CX + x} {-SRC_GROUND + y})">{char}</g>'
             f'<g transform="translate({CX} {GROUND}) scale({S}) translate({-SRC_CX} {-SRC_GROUND})">{p.get("world", "")}</g>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{world}</svg>'


# ---------------------------------------------------------------- props (flat, Dymos palette, no text)
def clipboard(c: dict, reveal: float) -> str:
    """A clipboard standing on the fork with a small line chart: solid past, then a dotted projection drawn forward
    (reveal 0..1) inside a soft range band. Source units, fork coordinates (forks top at y 122)."""
    x0, y0, w, h = 128, 56, 48, 64
    px = [x0 + 8, x0 + 15, x0 + 22, x0 + 27]          # past points
    py = [y0 + 48, y0 + 42, y0 + 45, y0 + 36]
    fx = [x0 + 27, x0 + 33, x0 + 40]                   # projection
    fy = [y0 + 36, y0 + 30, y0 + 22]
    past = ' '.join(f'{"M" if i == 0 else "L"}{a} {b}' for i, (a, b) in enumerate(zip(px, py)))
    proj = ' '.join(f'{"M" if i == 0 else "L"}{a} {b}' for i, (a, b) in enumerate(zip(fx, fy)))
    band = f'M{fx[0]} {fy[0]} L{fx[1]} {fy[1] - 4} L{fx[2]} {fy[2] - 7} L{fx[2]} {fy[2] + 7} L{fx[1]} {fy[1] + 4} Z'
    cw = (fx[-1] - fx[0] + 3) * reveal
    clip_id = f'cp{int(reveal * 1000)}'
    return (f'<defs><clipPath id="{clip_id}"><rect x="{fx[0] - 1}" y="{y0}" width="{cw}" height="{h}"/></clipPath></defs>'
            f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="4" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="3"/>'
            f'<rect x="{x0 + 16}" y="{y0 - 4}" width="16" height="8" rx="2" fill="{c["gold"]}"/>'
            f'<path d="M{x0 + 6} {y0 + 12} V{y0 + 54} H{x0 + w - 5}" fill="none" stroke="{c["paper_line"]}" stroke-width="2" stroke-linecap="round" opacity=".55"/>'
            f'<path d="{past}" fill="none" stroke="{c["line"]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<g clip-path="url(#{clip_id})"><path d="{band}" fill="{c["soft"]}"/>'
            f'<path d="{proj}" fill="none" stroke="{c["line"]}" stroke-width="3" stroke-linecap="round" stroke-dasharray="0.1 5"/></g>'
            f'<circle cx="{px[-1]}" cy="{py[-1]}" r="2.6" fill="{c["line"]}"/>')
