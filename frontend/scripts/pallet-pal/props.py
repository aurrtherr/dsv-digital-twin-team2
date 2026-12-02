"""Flat props in the Dymos palette for the tour animations. No text, letters or numbers.
Fork props are drawn in the fork's coordinates (the upper fork's top edge is y 122, the forks span x 124..176).
Scene props are in fixed source units: the free band above the character is y -4..40, x 22..188."""
from __future__ import annotations

import math

SW = 3          # prop outline weight (the mascot's face lines are 3.5-4)


def tick(c, cx, cy, r=7, show=1.0):
    """A tick in a filled circle (the ok colour). show 0..1 grows it in."""
    if show <= 0:
        return ''
    s = 0.4 + 0.6 * show
    return (f'<g transform="translate({cx} {cy}) scale({s})"><circle r="{r}" fill="{c["ok"]}"/>'
            f'<path d="M{-r * .45} 0 L{-r * .1} {r * .35} L{r * .5} {-r * .35}" fill="none" stroke="{c["paper"] if c["paper"] != "#16233A" else "#0E1726"}" '
            f'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></g>')


def box(c, x, y, w=36, h=28, tape=True, label=False):
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{c["box"]}"/>'
    if tape:
        out += f'<rect x="{x + w / 2 - 5}" y="{y}" width="10" height="{h * .46}" fill="{c["gold"]}"/>'
    if label:
        out += (f'<rect x="{x + 5}" y="{y + h * .5}" width="{w * .48}" height="{h * .36}" rx="2" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="1.5"/>'
                f'<path d="M{x + 8} {y + h * .62} H{x + 5 + w * .4} M{x + 8} {y + h * .74} H{x + 2 + w * .3}" stroke="{c["ink"]}" stroke-width="1.5" stroke-linecap="round" opacity=".6"/>')
    return out


def pallet(c, x, y, w=44):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="5" rx="2" fill="{c["gold"]}"/>'
            f'<rect x="{x}" y="{y + 7}" width="{w}" height="5" rx="2" fill="{c["gold"]}"/>'
            + ''.join(f'<rect x="{x + k * (w - 6) / 2}" y="{y + 3}" width="6" height="6" fill="{c["gold"]}"/>' for k in range(3)))


def binoculars(c):
    """On the fork, raised to eye level by the animation."""
    return (f'<rect x="132" y="104" width="38" height="16" rx="5" fill="{c["ink"]}"/>'
            f'<circle cx="140" cy="104" r="9" fill="{c["ink"]}"/><circle cx="162" cy="104" r="9" fill="{c["ink"]}"/>'
            f'<circle cx="140" cy="104" r="5" fill="{c["soft"]}"/><circle cx="162" cy="104" r="5" fill="{c["soft"]}"/>')


def magnifier(c, x=150, y=96, r=13, rot=-35):
    return (f'<g transform="rotate({rot} {x} {y})"><rect x="{x - 3}" y="{y + r - 1}" width="6" height="18" rx="3" fill="{c["ink"]}"/>'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c["soft"]}" fill-opacity=".55" stroke="{c["ink"]}" stroke-width="{SW + 1}"/>'
            f'<path d="M{x - 6} {y - 5} Q{x - 4} {y - 9} {x} {y - 9}" fill="none" stroke="{c["paper"] if c["paper"] != "#16233A" else "#EEF2F8"}" stroke-width="2" stroke-linecap="round" opacity=".8"/></g>')


def checklist(c, ticks: float):
    """A clipboard with three rows; ticks 0..3 grows the ticks in one by one."""
    x0, y0, w, h = 128, 56, 48, 64
    out = (f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="4" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="{SW}"/>'
           f'<rect x="{x0 + 16}" y="{y0 - 4}" width="16" height="8" rx="2" fill="{c["gold"]}"/>')
    for k in range(3):
        y = y0 + 16 + k * 15
        out += (f'<rect x="{x0 + 7}" y="{y - 5}" width="10" height="10" rx="2" fill="none" stroke="{c["ink"]}" stroke-width="2"/>'
                f'<path d="M{x0 + 22} {y} H{x0 + w - 7}" stroke="{c["paper_line"]}" stroke-width="2.5" stroke-linecap="round" opacity=".45"/>')
        t = max(0.0, min(1.0, ticks - k))
        if t > 0:
            # a drawn tick inside the box
            L = 16 * t
            out += (f'<path d="M{x0 + 9} {y} L{x0 + 12} {y + 3} L{x0 + 18} {y - 5}" fill="none" stroke="{c["ok"]}" stroke-width="3" '
                    f'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{L} 20"/>')
    return out


def signpost(c, hl: int = -1):
    """On the fork: a pole with three arrow boards (left, right, up-right); hl = the one gestured at (gold)."""
    out = f'<rect x="148" y="40" width="6" height="82" rx="3" fill="{c["ink"]}"/>'
    boards = [  # (path, fill index)
        'M127 52 L134 45 H162 V59 H134 Z',          # points left
        'M140 66 H170 L177 73 L170 80 H140 Z',       # points right
        'M136 88 H164 L171 95 L164 102 H136 Z',      # points right, lower
    ]
    for k, d in enumerate(boards):
        out += f'<path d="{d}" fill="{c["gold"] if k == hl else c["box"]}" stroke="{c["ink"]}" stroke-width="2" stroke-linejoin="round"/>'
    return out


def clock(c, ang: float):
    """A big clock face on the fork; ang = the long hand's angle in degrees (0 = 12 o'clock)."""
    cx, cy, r = 152, 92, 26
    marks = ''.join(f'<line x1="{cx + (r - 6) * math.sin(math.radians(a))}" y1="{cy - (r - 6) * math.cos(math.radians(a))}" '
                    f'x2="{cx + (r - 3) * math.sin(math.radians(a))}" y2="{cy - (r - 3) * math.cos(math.radians(a))}" stroke="{c["ink"]}" stroke-width="2" stroke-linecap="round"/>'
                    for a in range(0, 360, 90))
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="{SW + 1}"/>{marks}'
            f'<line x1="{cx}" y1="{cy}" x2="{cx + 10}" y2="{cy + 6}" stroke="{c["ink"]}" stroke-width="3.5" stroke-linecap="round"/>'
            f'<line x1="{cx}" y1="{cy}" x2="{cx + 19 * math.sin(math.radians(ang))}" y2="{cy - 19 * math.cos(math.radians(ang))}" stroke="{c["line"]}" stroke-width="3.5" stroke-linecap="round"/>'
            f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{c["gold"]}"/>'
            f'<path d="M{cx - 30} {cy - 18} A34 34 0 0 1 {cx - 12} {cy - 33}" fill="none" stroke="{c["line"]}" stroke-width="2.5" stroke-linecap="round"/>'
            f'<path d="M{cx - 31} {cy - 25} L{cx - 30} {cy - 18} L{cx - 23} {cy - 19}" fill="none" stroke="{c["line"]}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>')


def calendar(c, flip: float, line: float):
    """A wall calendar on the fork. flip 0..2 = pages turned (a page lifts away); line 0..1 = a rising line drawn on the page."""
    x0, y0, w, h = 128, 58, 48, 62
    page = (f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="4" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="{SW}"/>'
            f'<rect x="{x0}" y="{y0}" width="{w}" height="12" rx="4" fill="{c["body"]}"/>'
            f'<circle cx="{x0 + 14}" cy="{y0}" r="3" fill="{c["gold"]}"/><circle cx="{x0 + w - 14}" cy="{y0}" r="3" fill="{c["gold"]}"/>')
    grid = ''.join(f'<circle cx="{x0 + 9 + i * 10}" cy="{y0 + 22 + j * 9}" r="1.8" fill="{c["paper_line"]}" opacity=".35"/>' for i in range(4) for j in range(4))
    out = page + grid
    if line > 0:
        L = 60 * line
        out += (f'<path d="M{x0 + 7} {y0 + 52} L{x0 + 18} {y0 + 46} L{x0 + 27} {y0 + 48} L{x0 + 41} {y0 + 30}" fill="none" stroke="{c["line"]}" stroke-width="3.5" '
                f'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{L} 80"/>')
        if line >= 1:
            out += f'<path d="M{x0 + 34} {y0 + 30} L{x0 + 41} {y0 + 30} L{x0 + 41} {y0 + 37}" fill="none" stroke="{c["line"]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
    fr = flip - math.floor(flip)
    if 0 < fr < 1:          # the turning page lifts up and away (squashes upward around its top edge)
        sy = max(0.05, 1 - fr)
        out += (f'<g transform="translate(0 {y0}) scale(1 {sy}) translate(0 {-y0})" opacity="{1 - fr * .6}">{page}</g>')
    return out


def dial(c, ang: float):
    cx, cy, r = 152, 92, 24
    ticks_ = ''.join(f'<line x1="{cx + (r + 3) * math.sin(math.radians(a))}" y1="{cy - (r + 3) * math.cos(math.radians(a))}" '
                     f'x2="{cx + (r + 8) * math.sin(math.radians(a))}" y2="{cy - (r + 8) * math.cos(math.radians(a))}" stroke="{c["ink"]}" stroke-width="2" stroke-linecap="round" opacity=".6"/>'
                     for a in (-120, -60, 0, 60, 120))
    return (f'{ticks_}<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c["body"]}" stroke="{c["ink"]}" stroke-width="{SW}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r - 7}" fill="{c["soft"]}"/>'
            f'<g transform="rotate({ang} {cx} {cy})"><rect x="{cx - 3}" y="{cy - r + 2}" width="6" height="14" rx="3" fill="{c["gold"]}"/></g>')


def head_icon(c, x, y, show=1.0, col=None):
    if show <= 0:
        return ''
    col = col or c['body']
    s = 0.5 + 0.5 * show
    return (f'<g transform="translate({x} {y}) scale({s})" opacity="{min(1, show * 1.5)}"><circle cx="0" cy="-5" r="4.5" fill="{col}"/>'
            f'<path d="M-8 7 Q-8 -1 0 -1 Q8 -1 8 7 Z" fill="{col}"/></g>')


def bubble(c, x, y, w=44, h=28, tail_x=None):
    """A speech bubble with its tail pointing down-left to the antenna."""
    tx = x + 8 if tail_x is None else tail_x
    return (f'<path d="M{x + 8} {y} H{x + w - 8} Q{x + w} {y} {x + w} {y + 8} V{y + h - 8} Q{x + w} {y + h} {x + w - 8} {y + h} '
            f'H{tx + 10} L{tx} {y + h + 9} L{tx + 2} {y + h} H{x + 8} Q{x} {y + h} {x} {y + h - 8} V{y + 8} Q{x} {y} {x + 8} {y} Z" '
            f'fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="{SW}" stroke-linejoin="round"/>')


def bulb(c, cx, cy, glow=1.0):
    rays = ''.join(f'<line x1="{cx + 11 * math.cos(math.radians(a))}" y1="{cy - 2 + 11 * math.sin(math.radians(a))}" '
                   f'x2="{cx + (11 + 4 * glow) * math.cos(math.radians(a))}" y2="{cy - 2 + (11 + 4 * glow) * math.sin(math.radians(a))}" '
                   f'stroke="{c["gold"]}" stroke-width="2.2" stroke-linecap="round"/>' for a in (-150, -110, -70, -30)) if glow > 0 else ''
    return (f'{rays}<circle cx="{cx}" cy="{cy - 2}" r="7" fill="{c["gold"]}"/>'
            f'<rect x="{cx - 4}" y="{cy + 4}" width="8" height="5" rx="1.5" fill="{c["ink"]}"/>')


def truck_rear(c, x, y=78):
    """The back of a truck, doors open, for loading at the dock (behind the character)."""
    return (f'<rect x="{x}" y="{y}" width="60" height="64" rx="5" fill="{c["body"]}"/>'
            f'<rect x="{x + 6}" y="{y + 6}" width="48" height="44" rx="3" fill="{c["screen"]}"/>'
            f'<rect x="{x}" y="{y + 54}" width="60" height="8" rx="3" fill="{c["ink"]}"/>'
            f'<circle cx="{x + 46}" cy="{y + 70}" r="10" fill="{c["ink"]}"/><circle cx="{x + 46}" cy="{y + 70}" r="4" fill="{c["hub"]}"/>')


def board(c, x, y, show=1.0, nods=0):
    """A team board: three people with a progress bar each."""
    out = (f'<rect x="{x}" y="{y}" width="76" height="40" rx="5" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="{SW}"/>')
    for k in range(3):
        cy = y + 9 + k * 11
        out += head_icon(c, x + 10, cy + 2, 0.75 * show, c['box'])
        out += f'<rect x="{x + 20}" y="{cy - 2}" width="{(44, 34, 50)[k] * show}" height="6" rx="3" fill="{(c["ok"], c["line"], c["ok"])[k]}"/>'
    return out


def screen_wall(c, x, y, show=1.0):
    """A large wall display with a simple dashboard (bars and a line)."""
    bars = ''.join(f'<rect x="{x + 12 + k * 11}" y="{y + 34 - hh * show}" width="7" height="{hh * show}" rx="1.5" fill="{c["line"]}"/>'
                   for k, hh in enumerate((10, 16, 12, 20)))
    return (f'<rect x="{x}" y="{y}" width="84" height="46" rx="5" fill="{c["ink"]}"/>'
            f'<rect x="{x + 4}" y="{y + 4}" width="76" height="38" rx="3" fill="{c["screen"]}"/>{bars}'
            f'<path d="M{x + 58} {y + 30} L{x + 64} {y + 22} L{x + 70} {y + 25} L{x + 76} {y + 14}" fill="none" stroke="{c["gold"]}" stroke-width="2.5" '
            f'stroke-linecap="round" stroke-linejoin="round" opacity="{show}"/>'
            f'<rect x="{x + 38}" y="{y + 46}" width="8" height="6" fill="{c["ink"]}"/>')


def confetti(c, t: float):
    """A small burst from above the antenna; t 0..1. Pieces keep their colour (no flashing) and fade out at the end."""
    if t <= 0 or t >= 1:
        return ''
    cols = [c['gold'], c['box'], c['ok'], c['line'], c['gold'], c['body']]
    out = ''
    for k in range(14):
        a = math.radians(-160 + k * (140 / 13))
        sp = 46 + (k * 7) % 17
        x = 80 + math.cos(a) * sp * t
        y = 34 + math.sin(a) * sp * t + 60 * t * t
        rot = k * 37 + 300 * t
        op = 1 if t < 0.7 else (1 - t) / 0.3
        col = cols[k % len(cols)]
        shape = (f'<rect x="-2.5" y="-1.5" width="5" height="3" rx="1" fill="{col}"/>' if k % 2 else f'<circle r="2" fill="{col}"/>')
        out += f'<g transform="translate({x} {y}) rotate({rot})" opacity="{op:.2f}">{shape}</g>'
    return out


def headset(c):
    """Drawn on the body (front, moves with it)."""
    return (f'<path d="M38 92 Q38 64 80 64 Q122 64 122 92" fill="none" stroke="{c["ink"]}" stroke-width="4" stroke-linecap="round"/>'
            f'<rect x="30" y="86" width="10" height="18" rx="4" fill="{c["ink"]}"/><rect x="120" y="86" width="10" height="18" rx="4" fill="{c["ink"]}"/>'
            f'<path d="M35 104 Q38 120 56 120" fill="none" stroke="{c["ink"]}" stroke-width="3" stroke-linecap="round"/>'
            f'<circle cx="58" cy="120" r="3.5" fill="{c["gold"]}"/>')


def conveyor(c, x0, x1, y, phase=0.0):
    rollers = ''.join(f'<circle cx="{x}" cy="{y + 5}" r="3" fill="{c["ink"]}"/>' for x in range(int(x0) + 5, int(x1), 12))
    return (f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="10" rx="5" fill="none" stroke="{c["ink"]}" stroke-width="2.5"/>{rollers}')


def pen(c, x, y):
    return (f'<g transform="rotate(35 {x} {y})"><rect x="{x - 2.5}" y="{y - 22}" width="5" height="20" rx="2" fill="{c["body"]}"/>'
            f'<path d="M{x - 2.5} {y - 2} L{x} {y + 4} L{x + 2.5} {y - 2} Z" fill="{c["ink"]}"/></g>')


def writing(c, x0, y0, prog):
    """Hand-drawn squiggle lines (no letters) written progressively on a clipboard."""
    out = ''
    for k in range(3):
        t = max(0.0, min(1.0, prog * 3 - k))
        if t <= 0:
            continue
        y = y0 + 16 + k * 12
        d = f'M{x0 + 7} {y} q3 -4 6 0 t6 0 t6 0 t6 0 t6 0'
        out += f'<path d="{d}" fill="none" stroke="{c["line"]}" stroke-width="2.2" stroke-linecap="round" stroke-dasharray="{34 * t} 60"/>'
    return out


def blank_clipboard(c):
    x0, y0, w, h = 128, 56, 48, 64
    return (f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="4" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="{SW}"/>'
            f'<rect x="{x0 + 16}" y="{y0 - 4}" width="16" height="8" rx="2" fill="{c["gold"]}"/>')


def tick_label(c, x, y, show=1.0):
    if show <= 0:
        return ''
    return (f'<g transform="translate({x} {y}) rotate({-8 * (1 - show)}) scale({0.6 + 0.4 * show})">'
            f'<rect x="-9" y="-7" width="18" height="14" rx="3" fill="{c["ok"]}"/>'
            f'<path d="M-4 0 L-1 3 L5 -4" fill="none" stroke="{"#FFFFFF" if c["paper"] == "#FFFFFF" else "#0E1726"}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></g>')
