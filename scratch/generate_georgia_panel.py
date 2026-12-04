import os
import re
import sys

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

def render_section_divider(center_y, panel_w, hi_color='#999999', sh_color='#5e5e5e'):
    divider_w = panel_w * 0.80
    x_start = panel_w - divider_w
    top_y = center_y - 0.150
    bot_y = center_y
    return (
        f'  <!-- Section Divider at Center Y = {center_y:.2f}mm (Width = {divider_w:.3f}mm, Right-Aligned) -->\n'
        f'  <g>\n'
        f'    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}" />\n'
        f'    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}" />\n'
        f'  </g>'
    )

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

def render_text(font, text, center_x, baseline_y, scale, fill="#222222", comment=""):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in str(text)]
    total_w = sum(widths)
    start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(str(text), widths):
        if c != ' ':
            pd = get_simplified_glyph_path(font, c)
            res.append(f'    <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({scale:.6f}, {-scale:.6f})"><path d="{pd}" fill="{fill}"/></g>')
        curr += w
    return "\n".join(res)

def main():
    panel_w = 91.44
    panel_h = 128.50
    cols = [13.52 + i * 16.10 for i in range(5)]

    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    knob_scale = 10.0 * 25.4 / (72.0 * 1000.0)
    trim_scale = 8.0 * 25.4 / (72.0 * 1000.0)

    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "GEORGIA")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        render_text(ddin_bold, "GEORGIA", panel_w / 2.0, 8.000, title_scale, "#ffffff", "GEORGIA")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.1f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.1f}">',
        f'  <!-- Panel Background: 18 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.1f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (New module default placeholder: #5d5d5d neutral gray per AGENTS.md 6.6.2) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="88.900" fill="#5d5d5d" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Main Controls / Attenuverters at Y = 50.30mm) -->',
        render_section_divider(50.30, panel_w),
        '',
        '  <!-- Delineator Line 2 (Attenuverters / I/O Jacks at Y = 78.00mm) -->',
        render_section_divider(78.00, panel_w),
        '',
        '  <!-- Range Button Indicator Ring Track (R = 4.12mm, Stroke = 1.40mm) -->',
        f'  <circle cx="{cols[1]:.3f}" cy="18.000" r="4.120" fill="none" stroke="#3a3a3a" stroke-width="1.400"/>',
        ''
    ]
    svg_parts.extend(title_block)

    # Row 1 Knobs (Center Y = 18.00 mm, label Y = 12.500 mm, 10pt Bold)
    for idx, lbl in enumerate(["FREQ", "RANGE", "FINE", "SHAPE", "MORPH"]):
        svg_parts.append(render_text(ddin_cond_bold, lbl, cols[idx], 12.500, knob_scale, "#222222", f"{lbl} Label"))

    # Row 2 Knobs (Center Y = 31.20 mm, label Y = 25.700 mm, 10pt Bold)
    for idx, lbl in enumerate(["DENSITY", "DEPTH", "WINDOW", "SPREAD", "AMP"]):
        svg_parts.append(render_text(ddin_cond_bold, lbl, cols[idx], 25.700, knob_scale, "#222222", f"{lbl} Label"))

    # Row 3 Knobs (Center Y = 44.40 mm, label Y = 38.900 mm, 10pt Bold)
    for idx, lbl in enumerate(["TWIST", "ROT X", "ROT Y", "ROT Z", "STRETCH"]):
        svg_parts.append(render_text(ddin_cond_bold, lbl, cols[idx], 38.900, knob_scale, "#222222", f"{lbl} Label"))

    # Zone 3: CV Attenuverter Trimpots (8pt Regular)
    for idx, lbl in enumerate(["IN", "FREQ", "FINE", "SHAPE", "MORPH"]):
        svg_parts.append(render_text(ddin_cond, lbl, cols[idx], 53.000, trim_scale, "#222222", f"{lbl} Trim"))
    for idx, lbl in enumerate(["DENSITY", "DEPTH", "WINDOW", "SPREAD", "AMP"]):
        svg_parts.append(render_text(ddin_cond, lbl, cols[idx], 61.700, trim_scale, "#222222", f"{lbl} Trim"))
    for idx, lbl in enumerate(["TWIST", "ROT X", "ROT Y", "ROT Z", "STRETCH"]):
        svg_parts.append(render_text(ddin_cond, lbl, cols[idx], 70.400, trim_scale, "#222222", f"{lbl} Trim"))

    # Zone 4: Jacks (Center Y = 85.50, 96.50, 107.50, 118.50 -> Labels 81.10, 92.10, 103.10, 114.10, 8pt Regular)
    for idx, lbl in enumerate(["IN", "FREQ", "FINE", "SHAPE", "MORPH"]):
        svg_parts.append(render_text(ddin_cond, lbl, cols[idx], 81.100, trim_scale, "#222222", f"{lbl} Jack"))
    for idx, lbl in enumerate(["DENSITY", "DEPTH", "WINDOW", "SPREAD", "AMP"]):
        svg_parts.append(render_text(ddin_cond, lbl, cols[idx], 92.100, trim_scale, "#222222", f"{lbl} Jack"))
    for idx, lbl in enumerate(["TWIST", "ROT X", "ROT Y", "ROT Z", "STRETCH"]):
        svg_parts.append(render_text(ddin_cond, lbl, cols[idx], 103.100, trim_scale, "#222222", f"{lbl} Jack"))

    bottom_jacks = [17.50, 36.31, 55.13, 73.94]
    svg_parts.append(render_text(ddin_cond, "SYNC IN", bottom_jacks[0], 114.100, trim_scale, "#222222", "SYNC IN Jack"))
    svg_parts.append(render_text(ddin_cond, "X", bottom_jacks[1], 114.100, trim_scale, "#222222", "X Jack"))
    svg_parts.append(render_text(ddin_cond, "Y", bottom_jacks[2], 114.100, trim_scale, "#222222", "Y Jack"))
    svg_parts.append(render_text(ddin_cond, "SYNC OUT", bottom_jacks[3], 114.100, trim_scale, "#222222", "SYNC OUT Jack"))

    svg_parts.append('</svg>')

    os.makedirs('res', exist_ok=True)
    svg_path = 'res/Georgia.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Georgia', "\n".join(svg_parts) + "\n")
    print(f"Generated {svg_path} successfully.")

    # Render verification bitmap (171 x 240 at 4x resolution = 684 x 960)
    os.makedirs('scratch', exist_ok=True)
    verify_png = 'scratch/georgia_verify.png'
    cairosvg.svg2png(url=svg_path, write_to=verify_png, output_width=171 * 4, output_height=240 * 4)

    # Render MetaModule asset (171 x 240)
    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url=svg_path, write_to='metamodule/assets/Georgia.png', output_width=171, output_height=240)
    print("Rendered metamodule/assets/Georgia.png successfully.")

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (171 * 4) / panel_w

    # Knobs:
    kr = 4.75 * r_px
    # Row 1: FREQ (col 0), FINE (col 2), SHAPE (col 3), MORPH (col 4)
    draw.ellipse([cols[0] * r_px - kr, 21.59 * r_px - kr, cols[0] * r_px + kr, 21.59 * r_px + kr], outline='#ffaa00', width=2)
    for kx in cols[2:]:
        draw.ellipse([kx * r_px - kr, 21.59 * r_px - kr, kx * r_px + kr, 21.59 * r_px + kr], outline='#ffaa00', width=2)

    # Range button at cols[1] with illuminated ring (R = 4.12 mm, W = 1.40 mm)
    btn_r = 2.60 * r_px
    draw.ellipse([cols[1] * r_px - btn_r, 21.59 * r_px - btn_r,
                  cols[1] * r_px + btn_r, 21.59 * r_px + btn_r],
                 outline='#f0e442', width=2)
    ring_r = 4.12 * r_px
    draw.ellipse([cols[1] * r_px - ring_r, 21.59 * r_px - ring_r,
                  cols[1] * r_px + ring_r, 21.59 * r_px + ring_r],
                 outline='#d35fb7', width=2)

    # Row 2 & Row 3 Knobs (Y = 34.50, 47.50 mm)
    for ky in [34.50, 47.50]:
        for kx in cols:
            draw.ellipse([kx * r_px - kr, ky * r_px - kr, kx * r_px + kr, ky * r_px + kr], outline='#ffaa00', width=2)

    # Trimpots: 5 cols at Y = 59.50, 68.50, 77.50 mm
    tr = 2.5 * r_px
    for ty in [59.50, 68.50, 77.50]:
        for tx in cols:
            draw.ellipse([tx * r_px - tr, ty * r_px - tr, tx * r_px + tr, ty * r_px + tr], outline='#00ff88', width=2)

    # Jacks: Row 1 (89.50), Row 2 (99.00), Row 3 (108.50)
    jr = 4.15 * r_px
    for jy in [89.50, 99.00, 108.50]:
        for jx in cols:
            draw.ellipse([jx * r_px - jr, jy * r_px - jr, jx * r_px + jr, jy * r_px + jr], outline='#00e5ff', width=2)

    # Row 4 (118.00 mm): 4 bottom jacks
    for jx in bottom_jacks:
        draw.ellipse([jx * r_px - jr, 118.00 * r_px - jr, jx * r_px + jr, 118.00 * r_px + jr], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f"Rendered verification bitmap: {verify_png}")

if __name__ == '__main__':
    main()
