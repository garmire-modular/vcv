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

    path_d = svg_pen.getCommands()
    path_d = re.sub(r'(\d+\.\d+)', lambda m: f'{float(m.group(1)):.1f}', path_d)
    path_d = re.sub(r'([MLCQZHVmlcqzhv])', r' \1 ', path_d)
    path_d = re.sub(r'\s+', ' ', path_d).strip()
    return path_d


ddin_bold = TTFont('res/D-DIN-Bold.otf')
ddin_cond_bold = TTFont('res/D-DINCondensed-Bold.otf')
ddin_cond = TTFont('res/D-DINCondensed.otf')
qs_reg_font = TTFont('res/Quicksand-Regular.ttf')


def render_text(font, text, center_x, baseline_y, scale, fill, comment="", align="center"):
    text_str = str(text)
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in text_str]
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
    for c, w in zip(text_str, widths):
        if c != ' ':
            pd = get_simplified_glyph_path(font, c)
            res.append(
                f'    <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({scale:.6f}, {-scale:.6f})">'
                f'<path d="{pd}" fill="{fill}"/></g>'
            )
        curr += w
    return "\n".join(res)


def get_palette_badge_svg(module_name="Ildacord"):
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
                    lines = ['  <!-- Left Edge Color Badge (from scratch/palette/palette.json) -->',
                             '  <g id="palette-badge">']
                    curr_y = start_y
                    for b in bands:
                        bh = b.get("heightMm", 0.0)
                        hex_col = b.get("hex", b.get("color", "#5d5d5d"))
                        lines.append(
                            f'    <rect x="{start_x:.3f}" y="{curr_y:.3f}" width="{bw:.3f}" height="{bh:.3f}" '
                            f'fill="{hex_col}" stroke="none"/>'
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


def generate_ildacord_svg(skin):
    panel_w = 50.800   # 10 HP = 10 * 5.08 mm
    panel_h = 128.500  # Standard Eurorack 3U
    mid_x = panel_w / 2.0

    # 3-Column Primary Grid (Outer margins 7.00 mm, Center 25.40 mm)
    col3_x = [7.000, 25.400, 43.800]
    # 4-Column Lower Grid (Outer margins 7.00 mm, Pitch 12.267 mm)
    col4_x = [7.000, 19.267, 31.533, 43.800]

    bg_color = skin['bg_color']
    title_color = skin['title_color']
    version_color = skin['version_color']
    label_color = skin['label_color']
    hi_color = skin['hi_color']
    sh_color = skin['sh_color']
    ring_color = skin['ring_color']

    # Mandatory TYPOGRAPHY.md Scale Factors
    s_title = 0.005644     # 16 pt D-DIN-Bold
    s_version = 0.001600   # 4.5 pt Quicksand-Regular
    s_knob = 0.003528      # 10 pt D-DINCondensed-Bold
    s_trim = 0.002822      # 8 pt D-DINCondensed
    s_jack = 0.002822      # 8 pt D-DINCondensed

    svg = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.3f}mm" height="{panel_h:.3f}mm" viewBox="0 0 {panel_w:.3f} {panel_h:.3f}">',
        f'  <!-- Panel Background: 10 HP ({skin["name"]} Skin) -->',
        f'  <rect x="0" y="0" width="{panel_w:.3f}" height="{panel_h:.3f}" fill="{bg_color}" stroke="none"/>',
        get_palette_badge_svg("Ildacord"),
        '',
        '  <!-- ZONE 1: HEADER & TITLE -->',
        render_text(ddin_bold, "ILDACORD", mid_x, 8.000, s_title, title_color, "ILDACORD"),
        render_text(qs_reg_font, "v1.0.0", panel_w - 2.150, 8.000, s_version, version_color, "v1.0.0", align="right"),
        '',
        '  <!-- Top Capture Preview & Buffer Monitor Bezel (X = 7.40..43.40 mm, Y = 11.00..38.00 mm) -->',
        f'  <rect x="7.400" y="11.000" width="36.000" height="27.000" rx="1.500" fill="#101014" stroke="{ring_color}" stroke-width="0.350"/>',
        '',
        '  <!-- ZONE 2: PRIMARY CAPTURE KNOBS (3 Columns, Center Y = 49.50 mm, Label Y = 43.750 mm) -->',
        render_text(ddin_cond_bold, "FRAMES", col3_x[0], 43.750, s_knob, label_color, "FRAMES Knob"),
        render_text(ddin_cond_bold, "PPS", col3_x[1], 43.750, s_knob, label_color, "PPS Knob"),
        render_text(ddin_cond_bold, "THRESH", col3_x[2], 43.750, s_knob, label_color, "THRESH Knob"),
        '',
        render_section_divider(61.000, panel_w, hi_color, sh_color),
        '',
        '  <!-- ZONE 3: TRANSPORT & EXPORT BUTTONS (4 Columns, Center Y = 71.00 mm, Label Y = 67.000 mm) -->',
        render_text(ddin_cond, "START", col4_x[0], 67.000, s_trim, label_color, "START Button"),
        render_text(ddin_cond, "CLEAR", col4_x[1], 67.000, s_trim, label_color, "CLEAR Button"),
        render_text(ddin_cond, "STOP", col4_x[2], 67.000, s_trim, label_color, "STOP Button"),
        render_text(ddin_cond, "SAVE", col4_x[3], 67.000, s_trim, label_color, "SAVE Button"),
        '  <!-- Start & Save Status Indicator Ring Tracks (R = 3.20mm, Stroke = 0.85mm) -->',
        f'  <circle cx="{col4_x[0]:.3f}" cy="71.000" r="3.200" fill="none" stroke="{ring_color}" stroke-width="0.850"/>',
        f'  <circle cx="{col4_x[3]:.3f}" cy="71.000" r="3.200" fill="none" stroke="{ring_color}" stroke-width="0.850"/>',
        '',
        render_section_divider(81.000, panel_w, hi_color, sh_color),
        '',
        '  <!-- ZONE 4: I/O JACKS (3 Rows x 4 Columns, Bottom Anchor = 117.00 mm, Pitch = 13.00 mm) -->',
        '  <!-- Jack Row 1 (Transport & Sync, Center Y = 91.00 mm, Label Y = 86.000 mm) -->',
        render_text(ddin_cond, "START", col4_x[0], 86.000, s_jack, label_color, "START GATE"),
        render_text(ddin_cond, "SYNC IN", col4_x[1], 86.000, s_jack, label_color, "SYNC IN"),
        render_text(ddin_cond, "STOP", col4_x[2], 86.000, s_jack, label_color, "STOP GATE"),
        render_text(ddin_cond, "REC OUT", col4_x[3], 86.000, s_jack, label_color, "REC GATE OUT"),
        '',
        '  <!-- Jack Row 2 (Color & Blanking Inputs, Center Y = 104.00 mm, Label Y = 99.000 mm) -->',
        render_text(ddin_cond, "R", col4_x[0], 99.000, s_jack, label_color, "R IN"),
        render_text(ddin_cond, "G", col4_x[1], 99.000, s_jack, label_color, "G IN"),
        render_text(ddin_cond, "B", col4_x[2], 99.000, s_jack, label_color, "B IN"),
        render_text(ddin_cond, "BLANK", col4_x[3], 99.000, s_jack, label_color, "BLANK GATE IN"),
        '',
        '  <!-- Jack Row 3 (XYZ Inputs & Done Output, Center Y = 117.00 mm, Label Y = 112.000 mm) -->',
        render_text(ddin_cond, "X", col4_x[0], 112.000, s_jack, label_color, "X IN"),
        render_text(ddin_cond, "Y", col4_x[1], 112.000, s_jack, label_color, "Y IN"),
        render_text(ddin_cond, "Z", col4_x[2], 112.000, s_jack, label_color, "Z IN"),
        render_text(ddin_cond, "DONE", col4_x[3], 112.000, s_jack, label_color, "DONE TRIG OUT"),
        '</svg>'
    ]
    return "\n".join(svg) + "\n"


def main():
    skins = [
        {
            'name': 'Medium',
            'filename': 'res/Ildacord.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'version_color': '#aaaaaa',
            'label_color': '#222222',
            'hi_color': '#999999',
            'sh_color': '#5e5e5e',
            'ring_color': '#484848',
        },
        {
            'name': 'Light',
            'filename': 'res/Ildacord_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'version_color': '#666666',
            'label_color': '#222222',
            'hi_color': '#e4e4e4',
            'sh_color': '#a8a8a8',
            'ring_color': '#9e9e9e',
        },
        {
            'name': 'Dark',
            'filename': 'res/Ildacord_Dark.svg',
            'bg_color': '#333333',
            'title_color': '#c6c6c6',
            'version_color': '#888888',
            'label_color': '#ffffff',
            'hi_color': '#585858',
            'sh_color': '#202020',
            'ring_color': '#222222',
        },
    ]

    os.makedirs('res', exist_ok=True)
    for skin in skins:
        svg_content = generate_ildacord_svg(skin)
        with open(skin['filename'], 'w', encoding='utf-8') as f:
            f.write(svg_content)
        print(f"Generated {skin['filename']} ({skin['name']} skin) successfully.")

    panel_w = 50.800
    panel_h = 128.500
    target_h = 240
    target_w = round(target_h * (panel_w / panel_h))
    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url='res/Ildacord.svg', write_to='metamodule/assets/Ildacord.png',
                     output_width=target_w, output_height=target_h)
    print(f"Rendered metamodule/assets/Ildacord.png ({target_w}x{target_h}) successfully.")

    verify_png = 'scratch/ildacord_verify.png'
    cairosvg.svg2png(url='res/Ildacord.svg', write_to=verify_png,
                     output_width=target_w * 4, output_height=target_h * 4)
    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (target_w * 4) / panel_w

    col3_x = [7.000, 25.400, 43.800]
    col4_x = [7.000, 19.267, 31.533, 43.800]

    # Zone 2 Primary Knobs (R = 4.82 mm at Y = 49.50 mm)
    kr = 4.82 * r_px
    for kx in col3_x:
        draw.ellipse([kx * r_px - kr, 49.500 * r_px - kr, kx * r_px + kr, 49.500 * r_px + kr], outline='#ffaa00', width=2)

    # Zone 3 Buttons (R = 2.60 mm) & Indicator Rings (R = 3.20 mm) at Y = 71.00 mm
    br = 2.60 * r_px
    rr = 3.20 * r_px
    for idx, bx in enumerate(col4_x):
        draw.ellipse([bx * r_px - br, 71.000 * r_px - br, bx * r_px + br, 71.000 * r_px + br], outline='#f0e442', width=2)
        if idx in (0, 3):
            draw.ellipse([bx * r_px - rr, 71.000 * r_px - rr, bx * r_px + rr, 71.000 * r_px + rr], outline='#d35fb7', width=2)

    # Zone 4 Jacks (R = 3.89 mm across 3x4)
    jr = 3.89 * r_px
    for jy in [91.000, 104.000, 117.000]:
        for jx in col4_x:
            draw.ellipse([jx * r_px - jr, jy * r_px - jr, jx * r_px + jr, jy * r_px + jr], outline='#00aaff', width=2)

    im.save(verify_png)
    print(f"Saved verification image to {verify_png}.")


if __name__ == '__main__':
    main()
