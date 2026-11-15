import math
RED="#F0283C"; RED_D="#B5122A"; RED_DD="#6E0918"
PITH="#FFF4EC"; FLESH="#6E0A1E"
ARIL="#E4163A"; ARIL_L="#FF6A82"; ARIL_D="#9C0C26"

def crown_d(cx, top, w, h):
    x0, x1 = cx - w/2, cx + w/2; base = top + h
    pts = [(x0, base), (x0, top + h*0.15), (cx - w*0.25, top + h*0.55),
           (cx, top), (cx + w*0.25, top + h*0.55), (x1, top + h*0.15), (x1, base)]
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"

def aril_d(r):
    return (f"M0,{-r*1.3:.1f} C{r*0.55:.1f},{-r*1.08:.1f} {r:.1f},{-r*0.45:.1f} {r:.1f},{r*0.15:.1f} "
            f"C{r:.1f},{r*0.75:.1f} {r*0.5:.1f},{r:.1f} 0,{r:.1f} "
            f"C{-r*0.5:.1f},{r:.1f} {-r:.1f},{r*0.75:.1f} {-r:.1f},{r*0.15:.1f} "
            f"C{-r:.1f},{-r*0.45:.1f} {-r*0.55:.1f},{-r*1.08:.1f} 0,{-r*1.3:.1f} Z")

# seed layouts inside one sector (centre angle 0): (radius, angle offset)
LAYOUT = {
    3: ([(62, 0), (120, -26), (120, 26)], 26),
    5: ([(70, -24), (70, 24), (124, -38), (124, 0), (124, 38)], 21),
}

def build(per, sectors=3, rot=28, k=0.78, cx=256, cy=262, R=184, bg=None, flip=True):
    a = math.radians(rot); ca, sa = math.cos(a), math.sin(a)
    dx, dy = -sa, ca
    face_tf = f"translate({cx} {cy}) rotate({rot}) scale(1 {k})"
    def to_screen(fx, fy):
        fy *= k
        return cx + fx*ca - fy*sa, cy + fx*sa + fy*ca
    p = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">', '<defs>',
         f'<radialGradient id="dome" cx="0.25" cy="0.05" r="1.15"><stop offset="0" stop-color="{RED}"/><stop offset="0.5" stop-color="{RED_D}"/><stop offset="1" stop-color="{RED_DD}"/></radialGradient>',
         f'<radialGradient id="aril" cx="0.35" cy="0.3" r="0.8"><stop offset="0" stop-color="{ARIL_L}"/><stop offset="0.6" stop-color="{ARIL}"/><stop offset="1" stop-color="{ARIL_D}"/></radialGradient>',
         f'<radialGradient id="flesh" cx="0.5" cy="0.5" r="0.6"><stop offset="0" stop-color="#4A0613"/><stop offset="1" stop-color="{FLESH}"/></radialGradient>',
         '<linearGradient id="crown" x1="0.7" y1="0" x2="0.35" y2="1">'
         '<stop offset="0" stop-color="#FF6E7C"/><stop offset="0.45" stop-color="#F0283C"/><stop offset="1" stop-color="#B5122A"/></linearGradient>',
         '</defs>']
    if bg: p.append(f'<rect width="512" height="512" fill="{bg}"/>')
    if flip: p.append('<g transform="translate(512 0) scale(-1 1)">')
    p.append(f'<path d="M{-R},0 A{R},{R} 0 0 0 {R},0 Z" transform="translate({cx} {cy}) rotate({rot})" fill="url(#dome)"/>')
    crown = crown_d(0, -R - 76, 124, 90)
    for i in range(8, 0, -1):
        t = 3.2 * i
        p.append(f'<g transform="translate({dx*t:.1f} {dy*t:.1f})"><path d="{crown}" transform="{face_tf}" fill="{RED_D if i < 8 else RED_DD}"/></g>')
    p.append(f'<g transform="{face_tf}">')
    p.append(f'<path d="{crown}" fill="url(#crown)" stroke="url(#crown)" stroke-width="7" stroke-linejoin="round"/>')
    # shine: thin slivers along the lit (right, pre-flip) edges of the centre and right spikes
    cy0 = -R - 76
    p.append(f'<path d="M2,{cy0+9} L25,{cy0+47} L16,{cy0+51} L0,{cy0+24} Z" fill="#FFFFFF" opacity="0.55"/>')
    p.append(f'<path d="M57,{cy0+20} L57,{cy0+70} L50,{cy0+72} L50,{cy0+30} Z" fill="#FFFFFF" opacity="0.4"/>')
    p.append(f'<path d="M-56,{cy0+24} L-56,{cy0+66} L-51,{cy0+66} L-51,{cy0+32} Z" fill="#FFFFFF" opacity="0.18"/>')
    p.append(f'<circle r="{R}" fill="{RED}"/>')
    p.append(f'<circle r="{R-14}" fill="{PITH}"/>')
    p.append(f'<circle r="{R-22}" fill="url(#flesh)"/>')
    step = 360 / sectors
    start = -90 + step / 2          # walls between sectors; first sector centred at the top
    for i in range(sectors):
        wa = start + i * step
        rim = R - 20
        x1, y1 = rim*math.cos(math.radians(wa)), rim*math.sin(math.radians(wa))
        qx, qy = rim*0.5*math.cos(math.radians(wa + 9)), rim*0.5*math.sin(math.radians(wa + 9))
        p.append(f'<path d="M0,0 Q{qx:.1f},{qy:.1f} {x1:.1f},{y1:.1f}" stroke="{PITH}" stroke-width="8" fill="none" stroke-linecap="round"/>')
    p.append(f'<circle r="11" fill="{PITH}"/>')
    p.append('</g>')
    pts, r = LAYOUT[per]
    scale = min(1.0, (360 / sectors) / 120)          # narrower sections -> squeeze angles, shrink seeds
    pts = [(rad, off * scale) for rad, off in pts]
    r = r * (0.82 if scale < 1 else 1.0)
    arils = []
    for i in range(sectors):
        c = -90 + i * step
        for rad, off in pts:
            ang = c + off
            sx, sy = to_screen(rad*math.cos(math.radians(ang)), rad*math.sin(math.radians(ang)))
            arils.append((sy, sx, ang))
    for sy, sx, ang in sorted(arils):
        tf = f"translate({sx:.1f} {sy:.1f}) rotate({rot}) scale(1 {k}) rotate({ang - 90:.1f})"
        p.append(f'<path d="{aril_d(r)}" transform="translate(0 {r*0.3:.1f}) {tf}" fill="{ARIL_D}"/>')
        p.append(f'<path d="{aril_d(r)}" transform="{tf}" fill="url(#aril)"/>')
        hx, hy = (-r*0.32, -r*0.38) if not flip else (r*0.32, -r*0.38)   # keep highlight upper-left after flip
        p.append(f'<ellipse cx="{sx + hx:.1f}" cy="{sy + hy:.1f}" rx="{r*0.24:.1f}" ry="{r*0.16:.1f}" fill="#FFFFFF" opacity="0.85"/>')
    if flip: p.append('</g>')
    p.append('</svg>')
    return "\n".join(p)


open("pomegr_logo.svg", "w").write(build(3, 5))
open("pomegr_logo_dark.svg", "w").write(build(3, 5, bg="#1B1B1F"))
