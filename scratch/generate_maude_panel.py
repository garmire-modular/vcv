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

def render_font_text(font, text, center_x, baseline_y, scale, fill="#222222", comment=""):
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
    panel_w = 71.12
    panel_h = 128.50
    col_x = [8.56, 26.56, 44.56, 62.56]

    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    knob_scale = 10.0 * 25.4 / (72.0 * 1000.0)
    trim_scale = 8.0 * 25.4 / (72.0 * 1000.0)

    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "MAUDE")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    maude_title_block = [
        render_font_text(ddin_bold, "MAUDE", panel_w / 2.0, 8.000, title_scale, "#ffffff", "MAUDE")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.1f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.1f}">',
        f'  <!-- Panel Background: 14 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.1f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Placeholder #5d5d5d per Rule 6.6.2) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="88.900" fill="#5d5d5d" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Main Controls / Attenuverters at Y = 50.30mm) -->',
        render_section_divider(50.30, panel_w),
        '',
        '  <!-- Delineator Line 2 (Attenuverters / Jacks at Y = 78.00mm) -->',
        render_section_divider(78.00, panel_w),
        '',
        '  <!-- Range Button Indicator Ring Track (R = 4.12mm, Stroke = 1.40mm) -->',
        f'  <circle cx="{col_x[1]:.3f}" cy="18.000" r="4.120" fill="none" stroke="#3a3a3a" stroke-width="1.400"/>',
        ''
    ]
    svg_parts.extend(maude_title_block)

    # Zone 1 & 2: Main Parameter Knobs (All 12 in 10pt Bold D-DINCondensed-Bold)
    for i, lbl in enumerate(["FREQ", "RANGE", "FINE", "PHASE"]):
        svg_parts.append(render_font_text(ddin_cond_bold, lbl, col_x[i], 12.500, knob_scale, "#222222", f"Row 1: {lbl}"))
    for i, lbl in enumerate(["DIV", "RATIO", "SHAPE", "DEPTH"]):
        svg_parts.append(render_font_text(ddin_cond_bold, lbl, col_x[i], 25.700, knob_scale, "#222222", f"Row 2: {lbl}"))
    for i, lbl in enumerate(["SPLIT", "FOLD", "TWIST", "STRETCH"]):
        svg_parts.append(render_font_text(ddin_cond_bold, lbl, col_x[i], 38.900, knob_scale, "#222222", f"Row 3: {lbl}"))

    # Zone 3: CV Attenuverter Trimpots (All 12 in 8pt Regular D-DINCondensed)
    for i, lbl in enumerate(["FREQ", "FM", "FINE", "PHASE"]):
        svg_parts.append(render_font_text(ddin_cond, lbl, col_x[i], 53.000, trim_scale, "#222222", f"Trim 1: {lbl}"))
    for i, lbl in enumerate(["DIV", "RATIO", "SHAPE", "DEPTH"]):
        svg_parts.append(render_font_text(ddin_cond, lbl, col_x[i], 61.700, trim_scale, "#222222", f"Trim 2: {lbl}"))
    for i, lbl in enumerate(["SPLIT", "FOLD", "TWIST", "STRETCH"]):
        svg_parts.append(render_font_text(ddin_cond, lbl, col_x[i], 70.400, trim_scale, "#222222", f"Trim 3: {lbl}"))

    # Zone 4: I/O Jacks (All 16 in 8pt Regular D-DINCondensed)
    for i, lbl in enumerate(["FREQ", "FM", "FINE", "PHASE"]):
        svg_parts.append(render_font_text(ddin_cond, lbl, col_x[i], 81.100, trim_scale, "#222222", f"Jack 1: {lbl}"))
    for i, lbl in enumerate(["DIV", "RATIO", "SHAPE", "DEPTH"]):
        svg_parts.append(render_font_text(ddin_cond, lbl, col_x[i], 92.100, trim_scale, "#222222", f"Jack 2: {lbl}"))
    for i, lbl in enumerate(["SPLIT", "FOLD", "TWIST", "STRETCH"]):
        svg_parts.append(render_font_text(ddin_cond, lbl, col_x[i], 103.100, trim_scale, "#222222", f"Jack 3: {lbl}"))

    svg_parts.append(render_font_text(ddin_cond, "SYNC IN", col_x[0], 114.100, trim_scale, "#222222", "Jack 4: SYNC IN"))
    svg_parts.append(render_font_text(ddin_cond, "X", col_x[1], 114.100, trim_scale, "#222222", "Jack 4: X OUT"))
    svg_parts.append(render_font_text(ddin_cond, "Y", col_x[2], 114.100, trim_scale, "#222222", "Jack 4: Y OUT"))
    svg_parts.append(render_font_text(ddin_cond, "SYNC OUT", col_x[3], 114.100, trim_scale, "#222222", "Jack 4: SYNC OUT"))

    svg_parts.append('</svg>')

    os.makedirs('res', exist_ok=True)
    svg_path = 'res/Maude.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Maude', "\n".join(svg_parts) + "\n")
    print(f"Generated {svg_path} successfully (14 HP).")

    # Render verification bitmap (133 x 240 at 4x resolution = 532 x 960)
    verify_png = 'scratch/maude_verify.png'
    cairosvg.svg2png(url=svg_path, write_to=verify_png, output_width=133 * 4, output_height=240 * 4)

    # Render MetaModule asset (133 x 240)
    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url=svg_path, write_to='metamodule/assets/Maude.png', output_width=133, output_height=240)
    print("Rendered metamodule/assets/Maude.png successfully.")

    # Draw hardware component overlay for clearance verification
    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (133 * 4) / panel_w

    # Knobs at Y = [18.50, 32.00, 45.50]
    kr = 4.75 * r_px
    for i, ky in enumerate([18.50, 32.00, 45.50]):
        for j, kx in enumerate(col_x):
            if i == 0 and j == 1:
                # Range Button with illuminated ring (R = 4.12 mm, W = 1.40 mm)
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

    # Trimpots at Y = [56.50, 64.50, 72.50]
    tr = 2.4 * r_px
    for ty in [56.50, 64.50, 72.50]:
        for tx in col_x:
            draw.ellipse([tx * r_px - tr, ty * r_px - tr, tx * r_px + tr, ty * r_px + tr], outline='#00ff88', width=2)

    # Jacks at Y = [85.00, 96.00, 107.00, 118.00]
    jr = 4.0 * r_px
    for jy in [85.00, 96.00, 107.00, 118.00]:
        for jx in col_x:
            draw.ellipse([jx * r_px - jr, jy * r_px - jr, jx * r_px + jr, jy * r_px + jr], outline='#00aaff', width=2)

    im.save(verify_png)
    print("Saved verification image to scratch/maude_verify.png.")

if __name__ == '__main__':
    main()
