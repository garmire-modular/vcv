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


def render_text(font, text, x_pos, baseline_y, scale, fill, comment="", align="center"):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else hmtx[c][0] * scale for c in text]
    total_w = sum(widths)
    if align == "right":
        start_x = x_pos - total_w
    elif align == "left":
        start_x = x_pos
    else:
        start_x = x_pos - total_w / 2.0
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


def get_palette_badge_svg(module_name="PanopticonXL"):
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


def build_svg_panel(theme_name, bg_color, title_color, label_color, screen_bg, fonts):
    d_din_bold = fonts['d_din_bold']
    d_din_cond_bold = fonts['d_din_cond_bold']
    d_din_cond = fonts['d_din_cond']

    # Panel dimensions: 28 HP (142.24 mm x 128.50 mm)
    panel_w = 142.24
    panel_h = 128.50

    badge_svg = get_palette_badge_svg("PanopticonXL")

    # Display Canvas Box (Left section): 92 mm x 92 mm at (7.00, 15.50) mm
    disp_x = 7.00
    disp_y = 15.50
    disp_size = 92.00

    # Controls Column: X = 109.50 mm (centered between canvas edge 99.00 mm and output strip 1 left edge 120.09 mm)
    ctrl_x = 109.50

    # 7 Bottom Input Jacks beneath display canvas: 13.00 mm pitch, centered at X = 53.00 mm, Y = 117.00 mm
    jack_x = [14.00, 27.00, 40.00, 53.00, 66.00, 79.00, 92.00]
    jack_y = 117.00

    # Two Output Jack Strips of 8 (16 Outputs total):
    # Strip 1 (1-8) at X = 124.24 mm, Strip 2 (9-16) at X = 135.24 mm (142.24 - 7.00 mm), 13.00 mm pitch anchored at Y = 117.00 mm
    out_x1 = 124.24
    out_x2 = 135.24
    out_y = [26.00, 39.00, 52.00, 65.00, 78.00, 91.00, 104.00, 117.00]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        f'  <!-- Panel Background: 28 HP ({theme_name} Theme) -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="{bg_color}"/>',
        badge_svg,
        '',
        '  <!-- Field Canvas Frame Bezel (92mm x 92mm, Sharp Square Corners) -->',
        f'  <rect x="{disp_x:.3f}" y="{disp_y:.3f}" width="{disp_size:.3f}" height="{disp_size:.3f}" fill="{screen_bg}" stroke="#181818" stroke-width="0.600"/>',
        ''
    ]

    # Module title "PANOPTICON XL" in D-DIN Bold, 16pt (scale 0.005644), baseline 8mm, centered (X = 71.120 mm)
    title_scale = 16.0 * 25.4 / 72.0 / 1000.0
    svg_parts.append(render_text(d_din_bold, "PANOPTICON XL", panel_w / 2.0, 8.000, title_scale, title_color, "PANOPTICON XL", align="center"))

    # Control Knobs Labels (Single Vertical Row of 7 Full-Size Custom Knobs, Pitch = 16.00 mm)
    knob_y = [19.00 + i * 16.00 for i in range(7)]
    knob_label_scale = 8.5 * 25.4 / 72.0 / 1000.0   # 0.0029986
    jack_label_scale = 8.0 * 25.4 / 72.0 / 1000.0   # 0.0028222

    knob_labels = [
        "ARRANGEMENT",
        "LOCATION",
        "TRAIL",
        "LENGTH",
        "SPEAKERS",
        "SPEAKER GLOW",
        "FIELD"
    ]

    for i, lbl in enumerate(knob_labels):
        label_y = knob_y[i] - 6.20
        svg_parts.append(render_text(d_din_cond, lbl, ctrl_x, label_y, knob_label_scale, label_color, f"Knob {i+1}: {lbl}"))

    # Bottom Input Jacks Row (Y = 117.00 mm -> Label Y = 112.00 mm)
    jack_labels = ["AUDIO", "X", "Y", "ROTATION", "FOCUS", "CENTER", "SMOOTH"]
    for i, lbl in enumerate(jack_labels):
        svg_parts.append(render_text(d_din_cond, lbl, jack_x[i], jack_y - 5.00, jack_label_scale, label_color, f"Input: {lbl}"))

    # Right Output Columns Header ("OUT" centered across both columns at X = 129.740 mm) & Channel Labels 1-16
    out_header_x = (out_x1 + out_x2) / 2.0
    svg_parts.append(render_text(d_din_cond_bold, "OUT", out_header_x, 15.500, knob_label_scale, label_color, "Header: OUT"))
    for i in range(8):
        lbl1 = str(i + 1)
        svg_parts.append(render_text(d_din_cond, lbl1, out_x1, out_y[i] - 5.00, jack_label_scale, label_color, f"Output: {lbl1}"))
        lbl2 = str(i + 9)
        svg_parts.append(render_text(d_din_cond, lbl2, out_x2, out_y[i] - 5.00, jack_label_scale, label_color, f"Output: {lbl2}"))

    svg_parts.append('</svg>')
    return "\n".join(svg_parts) + "\n"


def main():
    fonts = {
        'd_din_bold': TTFont('res/D-DIN-Bold.otf'),
        'd_din_cond_bold': TTFont('res/D-DINCondensed-Bold.otf'),
        'd_din_cond': TTFont('res/D-DINCondensed.otf'),
    }

    skins = [
        {
            'name': 'Medium',
            'filename': 'res/PanopticonXL.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'label_color': '#222222',
            'screen_bg': '#1e1e1e'
        },
        {
            'name': 'Light',
            'filename': 'res/PanopticonXL_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'label_color': '#222222',
            'screen_bg': '#222222'
        },
        {
            'name': 'Dark',
            'filename': 'res/PanopticonXL_Dark.svg',
            'bg_color': '#333333',
            'title_color': '#c6c6c6',
            'label_color': '#ffffff',
            'screen_bg': '#141414'
        }
    ]

    os.makedirs('res', exist_ok=True)
    for skin in skins:
        svg_content = build_svg_panel(
            skin['name'],
            skin['bg_color'],
            skin['title_color'],
            skin['label_color'],
            skin['screen_bg'],
            fonts
        )
        with open(skin['filename'], 'w', encoding='utf-8') as f:
            f.write(svg_content)
        print(f"Generated {skin['filename']} ({skin['name']} skin) successfully.")

    panel_w = 142.24
    panel_h = 128.50
    png_h = 240
    png_w = int(round(png_h * (panel_w / panel_h)))  # 266 px

    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url='res/PanopticonXL.svg', write_to='metamodule/assets/PanopticonXL.png', output_width=png_w, output_height=png_h)
    print(f"Rendered metamodule/assets/PanopticonXL.png ({png_w}x{png_h}) successfully.")

    os.makedirs('scratch', exist_ok=True)
    verify_png = 'scratch/panopticonxl_verify.png'
    vw, vh = png_w * 4, png_h * 4
    cairosvg.svg2png(url='res/PanopticonXL.svg', write_to=verify_png, output_width=vw, output_height=vh)

    # Overlay physical component footprints for visual clearance inspection
    im = Image.open(verify_png).convert("RGBA")
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    sx = vw / panel_w
    sy = vh / panel_h

    # Knobs (r = 4.82 mm)
    kr_x = 4.82 * sx
    kr_y = 4.82 * sy
    ctrl_x = 109.50
    for i in range(7):
        cy = 19.00 + i * 16.00
        draw.ellipse([ctrl_x * sx - kr_x, cy * sy - kr_y, ctrl_x * sx + kr_x, cy * sy + kr_y],
                     outline=(255, 190, 0, 220), fill=(255, 190, 0, 45), width=3)

    # Bottom Jacks (r = 4.15 mm)
    jr_x = 4.15 * sx
    jr_y = 4.15 * sy
    for cx in [14.00, 27.00, 40.00, 53.00, 66.00, 79.00, 92.00]:
        cy = 117.00
        draw.ellipse([cx * sx - jr_x, cy * sy - jr_y, cx * sx + jr_x, cy * sy + jr_y],
                     outline=(0, 229, 255, 220), fill=(0, 229, 255, 45), width=3)

    # Output Strips 1-8 and 9-16 (r = 4.15 mm)
    for out_x in [124.24, 135.24]:
        for cy in [26.00, 39.00, 52.00, 65.00, 78.00, 91.00, 104.00, 117.00]:
            draw.ellipse([out_x * sx - jr_x, cy * sy - jr_y, out_x * sx + jr_x, cy * sy + jr_y],
                         outline=(120, 255, 120, 220), fill=(120, 255, 120, 45), width=3)

    combined = Image.alpha_composite(im, overlay).convert("RGB")
    combined.save(verify_png)
    print(f"Rendered verification overlay to {verify_png} ({vw}x{vh}) successfully.")


if __name__ == '__main__':
    main()
