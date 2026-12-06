import re
import os

def apply_skin_theme(svg_content, skin_name):
    """
    Transforms a standard Medium-skin SVG faceplate into Medium, Light, or Dark variant
    strictly complying with Garmire Design Directives & Stage 1 UI Audit specifications.
    Preserves palette badges intact.
    """
    # Normalize Medium skin deprecated label dark grays to canonical #222222 (outside palette-badge)
    if skin_name == 'Medium':
        badge_match = re.search(r'(<!--[^\n]*Palette Badge[^\n]*-->\s*<g id="palette-badge">.*?</g>|<g id="palette-badge">.*?</g>)', svg_content, re.DOTALL | re.IGNORECASE)
        badge_placeholder = "<!-- PALETTE_BADGE_PLACEHOLDER -->"
        if badge_match:
            badge_xml = badge_match.group(1)
            svg_content = svg_content[:badge_match.start()] + badge_placeholder + svg_content[badge_match.end():]
        else:
            badge_xml = None
        for c in ['#1c1c1c', '#2c2c2c', '#3c3c3c']:
            svg_content = re.sub(f'fill="{c}"', 'fill="#222222"', svg_content, flags=re.IGNORECASE)
        if badge_xml:
            svg_content = svg_content.replace(badge_placeholder, badge_xml)
        return svg_content

    # Isolate palette badge if present so its band colors are never altered
    badge_match = re.search(r'(<!--[^\n]*Palette Badge[^\n]*-->\s*<g id="palette-badge">.*?</g>|<g id="palette-badge">.*?</g>)', svg_content, re.DOTALL | re.IGNORECASE)
    badge_placeholder = "<!-- PALETTE_BADGE_PLACEHOLDER -->"
    if badge_match:
        badge_xml = badge_match.group(1)
        svg_content = svg_content[:badge_match.start()] + badge_placeholder + svg_content[badge_match.end():]
    else:
        badge_xml = None

    if skin_name == 'Light':
        # Background: #6e6e6e -> #c6c6c6
        svg_content = re.sub(r'fill="#6e6e6e"', 'fill="#c6c6c6"', svg_content)
        svg_content = re.sub(r'fill="#7c7c7c"', 'fill="#c6c6c6"', svg_content)
        # Title: #ffffff -> #333333
        svg_content = re.sub(r'fill="#ffffff"', 'fill="#333333"', svg_content)
        svg_content = re.sub(r'fill="#fff"', 'fill="#333333"', svg_content)
        # Version tag: #aaaaaa -> #666666
        svg_content = re.sub(r'fill="#aaaaaa"', 'fill="#666666"', svg_content)
        # Top Highlight: #999999 -> #e4e4e4
        svg_content = re.sub(r'fill="#999999"', 'fill="#e4e4e4"', svg_content)
        svg_content = re.sub(r'stroke="#999999"', 'stroke="#e4e4e4"', svg_content)
        # Bottom Shadow: #5e5e5e -> #a8a8a8
        svg_content = re.sub(r'fill="#5e5e5e"', 'fill="#a8a8a8"', svg_content)
        svg_content = re.sub(r'stroke="#5e5e5e"', 'stroke="#a8a8a8"', svg_content)
        # Button ring: #484848 -> #9e9e9e
        svg_content = re.sub(r'stroke="#484848"', 'stroke="#9e9e9e"', svg_content)
        # Dark labels stay/become #222222
        dark_grays = ['#1c1c1c', '#2c2c2c', '#111111', '#181818', '#1a1a1a', '#1e1e1e', '#242424', '#282828', '#2b2b2b', '#101412', '#151515', '#171712', '#1f1f1f', '#222', '#272727', '#333', '#333333', '#383838', '#3c3c3c']
        for c in dark_grays:
            svg_content = re.sub(f'fill="{c}"', 'fill="#222222"', svg_content)

    elif skin_name == 'Dark':
        # Background: #6e6e6e -> #333333
        svg_content = re.sub(r'fill="#6e6e6e"', 'fill="#333333"', svg_content)
        svg_content = re.sub(r'fill="#7c7c7c"', 'fill="#333333"', svg_content)
        # Title: #ffffff -> #c6c6c6
        svg_content = re.sub(r'fill="#ffffff"', 'fill="#c6c6c6"', svg_content)
        svg_content = re.sub(r'fill="#fff"', 'fill="#c6c6c6"', svg_content)
        # Version tag: #aaaaaa -> #888888
        svg_content = re.sub(r'fill="#aaaaaa"', 'fill="#888888"', svg_content)
        # Top Highlight: #999999 -> #585858
        svg_content = re.sub(r'fill="#999999"', 'fill="#585858"', svg_content)
        svg_content = re.sub(r'stroke="#999999"', 'stroke="#585858"', svg_content)
        # Bottom Shadow: #5e5e5e -> #202020
        svg_content = re.sub(r'fill="#5e5e5e"', 'fill="#202020"', svg_content)
        svg_content = re.sub(r'stroke="#5e5e5e"', 'stroke="#202020"', svg_content)
        # Button ring: #484848 -> #222222
        svg_content = re.sub(r'stroke="#484848"', 'stroke="#222222"', svg_content)
        # Dark labels & lines become #ffffff
        dark_grays = ['#1c1c1c', '#222222', '#2c2c2c', '#111111', '#181818', '#1a1a1a', '#1e1e1e', '#242424', '#282828', '#2b2b2b', '#101412', '#151515', '#171712', '#1f1f1f', '#222', '#272727', '#333', '#333333', '#383838', '#3c3c3c']
        for c in dark_grays:
            svg_content = re.sub(f'fill="{c}"', 'fill="#ffffff"', svg_content)
            svg_content = re.sub(f'stroke="{c}"', 'stroke="#ffffff"', svg_content)

    if badge_xml:
        svg_content = svg_content.replace(badge_placeholder, badge_xml)

    return svg_content

def render_link_arrow(cx, cy, color='#222222'):
    """Crisp vector right-pointing arrow (X -> Y link indicator) centered at (cx, cy) mm.
    3.00mm wide x 1.44mm tall, closed path in mm coordinates so NanoSVG/CairoSVG render it sharply
    and apply_skin_theme() recolors #222222 -> #ffffff automatically in Dark skin."""
    x0 = cx - 1.50
    xn = cx + 0.35
    xt = cx + 1.50
    y_st = cy - 0.18
    y_sb = cy + 0.18
    y_ht = cy - 0.72
    y_hb = cy + 0.72
    d = (
        f"M {x0:.3f} {y_st:.3f} "
        f"L {xn:.3f} {y_st:.3f} "
        f"L {xn:.3f} {y_ht:.3f} "
        f"L {xt:.3f} {cy:.3f} "
        f"L {xn:.3f} {y_hb:.3f} "
        f"L {xn:.3f} {y_sb:.3f} "
        f"L {x0:.3f} {y_sb:.3f} Z"
    )
    return (
        f'  <!-- Label: "X -> Y link arrow" at ({cx:.2f}, {cy:.2f}) -->\n'
        f'  <path d="{d}" fill="{color}"/>'
    )


def render_bracket_lines(cx, text_w, baseline_y, x_left, x_right, cap_h=2.0, gap=1.0, color='#222222', thickness=0.25):
    """Subtle flanking horizontal bracket lines for a single centered group/row label
    (docs/module_design.md A1 Non-Duplication Standard). Returns two thin rects on either
    side of the centered label, vertically centred on the label's cap height."""
    y = baseline_y - cap_h / 2.0 - thickness / 2.0
    lx0, lx1 = x_left, cx - text_w / 2.0 - gap
    rx0, rx1 = cx + text_w / 2.0 + gap, x_right
    out = [f'  <!-- Group bracket lines (centered label at X={cx:.2f}, baseline {baseline_y:.2f}) -->']
    if lx1 - lx0 > 0.5:
        out.append(f'  <rect x="{lx0:.3f}" y="{y:.3f}" width="{lx1 - lx0:.3f}" height="{thickness:.3f}" fill="{color}" />')
    if rx1 - rx0 > 0.5:
        out.append(f'  <rect x="{rx0:.3f}" y="{y:.3f}" width="{rx1 - rx0:.3f}" height="{thickness:.3f}" fill="{color}" />')
    return '\n'.join(out)


def text_width_mm(font, text, scale):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    return sum(hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in str(text))


_PALETTE_CACHE = None
_PALETTE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'palette', 'palette.json')


def load_palette():
    """Loads scratch/palette/palette.json (authoritative badge source, keyed by slug)."""
    global _PALETTE_CACHE
    if _PALETTE_CACHE is None:
        import json
        with open(_PALETTE_PATH, 'r', encoding='utf-8') as f:
            _PALETTE_CACHE = json.load(f)
    return _PALETTE_CACHE


def palette_badge_width(panel_w_mm):
    """A4 standard: 1.35 mm on 3-6 HP panels (<= 31.0 mm), 2.54 mm on >= 8 HP panels."""
    return 1.35 if panel_w_mm <= 31.0 else 2.54


def get_palette_badge_svg(slug, panel_w_mm):
    """Returns the <g id="palette-badge"> block for slug, synced from palette.json."""
    pal = load_palette()
    if slug not in pal:
        raise KeyError(f"Module '{slug}' missing from scratch/palette/palette.json")
    bw = palette_badge_width(panel_w_mm)
    y = 19.800
    lines = [
        '  <!-- Left Edge Color Badge (Synced from scratch/palette/palette.json) -->',
        '  <g id="palette-badge">',
    ]
    for b in pal[slug]['bands']:
        h = float(b['heightMm'])
        lines.append(f'    <rect x="0.000" y="{y:.3f}" width="{bw:.3f}" height="{h:.3f}" fill="{b["hex"].upper()}" stroke="none"/>')
        y += h
    lines.append('  </g>')
    return '\n'.join(lines)


def apply_palette_badge(svg_content, slug):
    """Replaces (or inserts) the palette badge in svg_content with the palette.json-synced badge."""
    pal = load_palette()
    if slug not in pal:
        return svg_content
    m = re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', svg_content)
    if not m:
        return svg_content
    badge = get_palette_badge_svg(slug, float(m.group(1)))
    pat = re.compile(r'[ \t]*(?:<!--[^\n]*?Badge[^\n]*?-->\s*)?<g id="palette-badge">.*?</g>', re.S | re.I)
    if pat.search(svg_content):
        return pat.sub(lambda _m: badge, svg_content, count=1)
    # Insert right after the background rect (first <rect ...> after <svg>)
    bg = re.search(r'(<svg[^>]*>\s*(?:<!--.*?-->\s*)*<rect[^>]*/?>)', svg_content, re.S)
    if bg:
        return svg_content[:bg.end()] + '\n' + badge + svg_content[bg.end():]
    return svg_content


def write_triple_skins(slug, base_svg_content):
    """Writes Medium, Light, Dark SVGs for the given module slug."""
    base_svg_content = apply_palette_badge(base_svg_content, slug)
    skins = [
        ('Medium', f'res/{slug}.svg'),
        ('Light', f'res/{slug}_Light.svg'),
        ('Dark', f'res/{slug}_Dark.svg'),
    ]
    os.makedirs('res', exist_ok=True)
    for name, path in skins:
        content = apply_skin_theme(base_svg_content, name)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Generated {path} ({name} skin) successfully.")
