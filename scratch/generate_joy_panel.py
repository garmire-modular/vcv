import json
import os
from pathlib import Path
import re

# Ensure MSYS2 DLLs are found for cairosvg / libcairo
msys_bin = r'C:\msys64\mingw64\bin'
if os.path.exists(msys_bin):
    os.environ['PATH'] = msys_bin + os.path.pathsep + os.environ.get('PATH', '')
    if hasattr(os, 'add_dll_directory'):
        try:
            os.add_dll_directory(msys_bin)
        except Exception:
            pass

from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
import pathops
import cairosvg
from PIL import Image, ImageDraw


def clean_svg_path_numbers(d_str):
    d_str = re.sub(r'([MLCQZHVmlcqzhv])', r' \1 ', d_str)
    tokens = d_str.split()
    out = []
    for t in tokens:
        if re.match(r'^-?\d+(\.\d+)?$', t):
            out.append(f'{float(t):.1f}')
        else:
            out.append(t)
    return ' '.join(out)


def get_simplified_glyph_path(font, char):
    cmap = font.getBestCmap()
    gname = cmap[ord(char)] if cmap and ord(char) in cmap else char
    gset = font.getGlyphSet()

    path = pathops.Path()
    pen = pathops.PathPen(path)
    gset[gname].draw(pen)

    simplified = pathops.simplify(path)
    svg_pen = SVGPathPen(None)
    simplified.draw(svg_pen)

    return clean_svg_path_numbers(svg_pen.getCommands())


def render_text(font, text, center_x, baseline_y, scale, fill, comment="", align="center"):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else hmtx[c][0] * scale for c in text]
    total_w = sum(widths)
    if align == "right":
        start_x = center_x - total_w
    elif align == "left":
        start_x = center_x
    else:
        start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(text, widths):
        if c != ' ':
            pd = get_simplified_glyph_path(font, c)
            res.append(
                f'  <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({scale:.6f}, {-scale:.6f})">'
                f'<path d="{pd}" fill="{fill}"/></g>'
            )
        curr += w
    return "\n".join(res)


def get_palette_badge_svg(module_name="Joy"):
    palette_path = Path("scratch/palette/palette.json")
    if palette_path.exists():
        try:
            with open(palette_path, "r", encoding="utf-8") as f:
                pal_data = json.load(f)
            if module_name in pal_data:
                entry = pal_data[module_name]
                geom = entry.get("badgeGeometry", {})
                bw = geom.get("widthMm", 2.54)
                start_y = geom.get("y", 19.8)
                start_x = geom.get("x", 0.0)
                bands = entry.get("bands", [])
                if bands:
                    lines = [
                        '  <!-- Left Edge Color Badge (from scratch/palette/palette.json) -->',
                        '  <g id="palette-badge">'
                    ]
                    curr_y = start_y
                    for b in bands:
                        bh = b.get("heightMm", 0.0)
                        hex_col = b.get("hex", "#5d5d5d")
                        lines.append(
                            f'    <rect x="{start_x:.3f}" y="{curr_y:.3f}" width="{bw:.3f}" height="{bh:.3f}" fill="{hex_col}" stroke="none"/>'
                        )
                        curr_y += bh
                    lines.append('  </g>')
                    return "\n".join(lines)
        except Exception as e:
            print(f"Warning: could not load palette.json: {e}")
    return '''  <!-- Left Edge Color Badge (Placeholder #5d5d5d) -->
  <g id="palette-badge">
    <rect x="0.000" y="19.800" width="2.540" height="88.900" fill="#5d5d5d" stroke="none"/>
  </g>'''


def render_section_divider(center_y, panel_w, hi_color, sh_color):
    divider_w = panel_w * 0.80
    x_start = panel_w - divider_w
    top_y = center_y - 0.150
    bot_y = center_y

    return f'''  <!-- Section Divider at Center Y = {center_y:.2f}mm (Width = {divider_w:.3f}mm, Right-Aligned, Total Height = 0.300mm) -->
  <g>
    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}"/>
    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}"/>
  </g>'''


def build_svg_panel(skin, fonts):
    ddin_bold = fonts['ddin_bold']
    ddin_cond_bold = fonts['ddin_cond_bold']
    ddin_cond = fonts['ddin_cond']

    panel_w = 71.12   # 14 HP = 14 * 5.08 mm
    panel_h = 128.50  # Standard Eurorack 3U height
    col_knob_x = [8.56, 26.56, 44.56, 62.56]            # 4 columns (18.00 mm pitch)
    col_jack_x = [8.56, 22.06, 35.56, 49.06, 62.56]     # 5 columns (13.50 mm pitch)

    badge_svg = get_palette_badge_svg("Joy")

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.1f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.1f}">',
        f'  <!-- Panel Background: 14 HP ({skin["name"]} Skin) -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.1f}" fill="{skin["bg_color"]}"/>',
        badge_svg,
        '',
        render_section_divider(56.00, panel_w, skin['hi_color'], skin['sh_color']),
        '',
        render_section_divider(81.00, panel_w, skin['hi_color'], skin['sh_color']),
        '',
        '  <!-- Range Button Indicator Ring Track (R = 4.12mm, Stroke = 1.40mm) -->',
        f'  <circle cx="{col_knob_x[1]:.3f}" cy="18.000" r="4.120" fill="none" stroke="{skin["ring_color"]}" stroke-width="1.400"/>',
        ''
    ]

    # Title "JOY" in D-DIN-Bold, 16 pt (scale 0.005644), Y baseline 8.000 mm
    title_scale = 16.0 * 25.4 / 72.0 / 1000.0
    svg_parts.append(render_text(ddin_bold, "JOY", panel_w / 2.0, 8.000, title_scale, skin['title_color'], "JOY"))

    # Zone 1 & 2: Main Parameter Knobs (3 rows x 4 cols, D-DINCondensed-Bold 10 pt, baseline -5.75 mm)
    knob_scale = 10.0 * 25.4 / 72.0 / 1000.0  # 0.003528

    row1_labels = ["FREQ", "RANGE", "FINE", "HEIGHT"]
    for i, lbl in enumerate(row1_labels):
        svg_parts.append(render_text(ddin_cond_bold, lbl, col_knob_x[i], 12.250, knob_scale, skin['label_color'], f"Row 1: {lbl}"))

    row2_labels = ["SMOOTH", "REFRESH", "LINES", "DECAY"]
    for i, lbl in enumerate(row2_labels):
        svg_parts.append(render_text(ddin_cond_bold, lbl, col_knob_x[i], 27.750, knob_scale, skin['label_color'], f"Row 2: {lbl}"))

    row3_labels = ["WINDOW", "TILT", "OCCLUSION", "ZFADE"]
    for i, lbl in enumerate(row3_labels):
        svg_parts.append(render_text(ddin_cond_bold, lbl, col_knob_x[i], 43.250, knob_scale, skin['label_color'], f"Row 3: {lbl}"))

    # Zone 3: CV Attenuverter Trimpots (2 rows x 4 cols, D-DINCondensed 8 pt, baseline -4.00 mm)
    small_scale = 8.0 * 25.4 / 72.0 / 1000.0  # 0.002822

    trim1_labels = ["FREQ", "AUDIO", "HEIGHT", "SMOOTH"]
    for i, lbl in enumerate(trim1_labels):
        svg_parts.append(render_text(ddin_cond, lbl, col_knob_x[i], 60.000, small_scale, skin['label_color'], f"Trim 1: {lbl}"))

    trim2_labels = ["LINES", "DECAY", "WINDOW", "TILT"]
    for i, lbl in enumerate(trim2_labels):
        svg_parts.append(render_text(ddin_cond, lbl, col_knob_x[i], 70.500, small_scale, skin['label_color'], f"Trim 2: {lbl}"))

    # Zone 4: I/O Jacks (3 rows x 5 cols, D-DINCondensed 8 pt, baseline -5.00 mm)
    jack1_labels = ["SYNC IN", "FREQ", "AUDIO", "LOCK", "HEIGHT"]
    for i, lbl in enumerate(jack1_labels):
        svg_parts.append(render_text(ddin_cond, lbl, col_jack_x[i], 86.000, small_scale, skin['label_color'], f"Jack 1: {lbl}"))

    jack2_labels = ["SMOOTH", "LINES", "DECAY", "WINDOW", "TILT"]
    for i, lbl in enumerate(jack2_labels):
        svg_parts.append(render_text(ddin_cond, lbl, col_jack_x[i], 99.000, small_scale, skin['label_color'], f"Jack 2: {lbl}"))

    jack3_labels = ["ZFADE", "X", "Y", "Z", "SYNC OUT"]
    for i, lbl in enumerate(jack3_labels):
        svg_parts.append(render_text(ddin_cond, lbl, col_jack_x[i], 112.000, small_scale, skin['label_color'], f"Jack 3: {lbl}"))

    # Centered OUT sublabel beneath X / Y / Z outputs at Y = 124.50 mm
    svg_parts.append(render_text(ddin_cond, "OUT", col_jack_x[2], 124.500, small_scale, skin['label_color'], "OUT Sub"))

    svg_parts.append('</svg>')
    return "\n".join(svg_parts) + "\n"


def main():
    fonts = {
        'ddin_bold': TTFont('res/D-DIN-Bold.otf'),
        'ddin_cond_bold': TTFont('res/D-DINCondensed-Bold.otf'),
        'ddin_cond': TTFont('res/D-DINCondensed.otf'),
    }

    skins = [
        {
            'name': 'Medium',
            'filename': 'res/Joy.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'label_color': '#222222',
            'hi_color': '#999999',
            'sh_color': '#5e5e5e',
            'ring_color': '#484848'
        },
        {
            'name': 'Light',
            'filename': 'res/Joy_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'label_color': '#222222',
            'hi_color': '#e4e4e4',
            'sh_color': '#a8a8a8',
            'ring_color': '#9e9e9e'
        },
        {
            'name': 'Dark',
            'filename': 'res/Joy_Dark.svg',
            'bg_color': '#333333',
            'title_color': '#c6c6c6',
            'label_color': '#ffffff',
            'hi_color': '#585858',
            'sh_color': '#202020',
            'ring_color': '#222222'
        }
    ]

    os.makedirs('res', exist_ok=True)
    for skin in skins:
        svg_content = build_svg_panel(skin, fonts)
        with open(skin['filename'], 'w', encoding='utf-8') as f:
            f.write(svg_content)
        print(f"Generated {skin['filename']} ({skin['name']} skin) successfully.")

    panel_w = 71.12
    col_knob_x = [8.56, 26.56, 44.56, 62.56]
    col_jack_x = [8.56, 22.06, 35.56, 49.06, 62.56]

    # Render MetaModule asset (133 x 240)
    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url='res/Joy.svg', write_to='metamodule/assets/Joy.png', output_width=133, output_height=240)
    print("Rendered metamodule/assets/Joy.png successfully.")

    # Render verification bitmaps (133 x 240 at 4x resolution = 532 x 960)
    verify_png = 'scratch/joy_verify.png'
    cairosvg.svg2png(url='res/Joy.svg', write_to=verify_png, output_width=133 * 4, output_height=240 * 4)

    dark_verify_png = 'scratch/joy_dark_verify.png'
    cairosvg.svg2png(url='res/Joy_Dark.svg', write_to=dark_verify_png, output_width=133 * 4, output_height=240 * 4)
    print("Rendered scratch/joy_dark_verify.png successfully.")

    # Draw hardware component overlay for clearance verification on Medium render
    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (133 * 4) / panel_w

    kr = 4.75 * r_px
    for i, ky in enumerate([18.00, 33.50, 49.00]):
        for j, kx in enumerate(col_knob_x):
            if i == 0 and j == 1:
                btn_r = 2.60 * r_px
                draw.ellipse([kx * r_px - btn_r, ky * r_px - btn_r,
                              kx * r_px + btn_r, ky * r_px + btn_r],
                             outline='#f0e442', width=2)
                ring_r = 4.12 * r_px
                draw.ellipse([kx * r_px - ring_r, ky * r_px - ring_r,
                              kx * r_px + ring_r, ky * r_px + ring_r],
                             outline='#d35fb7', width=2)
            else:
                draw.ellipse([kx * r_px - kr, ky * r_px - kr, kx * r_px + kr, ky * r_px + kr], outline='#ffaa00', width=2)

    tr = 2.4 * r_px
    for ty in [64.00, 74.50]:
        for tx in col_knob_x:
            draw.ellipse([tx * r_px - tr, ty * r_px - tr, tx * r_px + tr, ty * r_px + tr], outline='#00ff88', width=2)

    jr = 4.0 * r_px
    for jy in [91.00, 104.00, 117.00]:
        for jx in col_jack_x:
            draw.ellipse([jx * r_px - jr, jy * r_px - jr, jx * r_px + jr, jy * r_px + jr], outline='#00aaff', width=2)

    im.save(verify_png)
    print("Saved verification image to scratch/joy_verify.png.")


if __name__ == '__main__':
    main()
