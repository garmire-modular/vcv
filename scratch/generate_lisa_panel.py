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

def render_qs_text(font, text, center_x, baseline_y, scale, fill, comment="", pt_size=None):
    text_str = str(text)
    if pt_size is not None:
        use_font = font if font else ddin_cond
        use_scale = pt_size * 25.4 / (72.0 * 1000.0)
    elif font == ddin_bold:
        use_font = ddin_bold
        use_scale = scale
    elif 'knob' in comment.lower() or 'button' in comment.lower() or 'header' in comment.lower():
        use_font = ddin_cond_bold
        use_scale = 10.0 * 25.4 / (72.0 * 1000.0)  # 10pt = 0.003528
    else:
        use_font = ddin_cond
        use_scale = 8.0 * 25.4 / (72.0 * 1000.0)   # 8pt = 0.002822
    
    cmap = use_font.getBestCmap()
    hmtx = use_font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * use_scale if ord(c) in cmap else 500 * use_scale for c in text_str]
    total_w = sum(widths)
    start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(text_str, widths):
        if c != ' ':
            pd = get_simplified_glyph_path(use_font, c)
            res.append(f'    <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({use_scale:.6f}, {-use_scale:.6f})"><path d="{pd}" fill="{fill}"/></g>')
        curr += w
    return "\n".join(res)

def main():
    node_font = ddin_bold
    qs_font = ddin_cond
    panel_w = 50.80
    panel_h = 128.50

    # Title "LISA" in D-DIN-Bold (16pt, scale 0.005644, baseline 7.620)
    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "LISA")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    lisa_title_block = [
        '  <!-- Label: "LISA" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, "LISA", panel_w / 2.0, 8.000, title_scale, "#ffffff", "LISA")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.1f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.1f}">',
        f'  <!-- Panel Background: 10 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.1f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Generate class: charcoal top anchor, lavender and deep petrol bands, flush X=0, width 2.540mm) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="28.448" fill="#1A1A1A" stroke="none"/>',
        '    <rect x="0.000" y="48.248" width="2.540" height="19.558" fill="#B8A0E8" stroke="none"/>',
        '    <rect x="0.000" y="67.806" width="2.540" height="40.894" fill="#005566" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Main Controls / Attenuverters at Y = 63.50mm) -->',
        render_section_divider(63.50, panel_w),
        '',
        '  <!-- Delineator Line 2 (Attenuverters / I/O Jacks at Y = 86.00mm) -->',
        render_section_divider(86.00, panel_w),
        '',
        '  <!-- Range Button Indicator Ring Track (R = 4.12mm, Stroke = 1.40mm) -->',
        '  <circle cx="25.400" cy="21.590" r="4.120" fill="none" stroke="#3a3a3a" stroke-width="1.400"/>',
        ''
    ]
    svg_parts.extend(lisa_title_block)
    # Columns:
    # 2-Knob Columns: 9.40, 41.40 mm (Center = 25.40 mm)
    # 3-Column Ports & Trimpots: 9.40, 25.40, 41.40 mm (Equal 16.00 mm pitch, 9.40 mm margin)
    # 4-Column Jacks Row 3: 7.40, 19.40, 31.40, 43.40 mm (Equal 12.00 mm pitch, 7.40 mm margin)

    # Row 1 Knobs & Range Button: FREQ, RANGE, FINE (Knob center Y = 21.59, label Y = 14.500)
    svg_parts.append(render_qs_text(ddin_cond_bold, "FREQ", 9.40, 14.500, 0.003528, "#222222", "FREQ Knob Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "RANGE", 25.40, 14.500, 0.003528, "#222222", "RANGE Button Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "FINE", 41.40, 14.500, 0.003528, "#222222", "FINE Knob Label", pt_size=10.0))

    # Row 2 Knobs: RATIO X & Y (Knob center Y = 37.00, label Y = 30.500)
    svg_parts.append(render_qs_text(ddin_cond_bold, "X", 9.40, 30.500, 0.003528, "#222222", "X Ratio Knob Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "RATIO", 25.40, 30.500, 0.003528, "#222222", "RATIO Group Header", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "Y", 41.40, 30.500, 0.003528, "#222222", "Y Ratio Knob Label", pt_size=10.0))

    # Row 3 Knobs: PHASE & STRETCH (Knob center Y = 52.50, label Y = 45.800)
    svg_parts.append(render_qs_text(ddin_cond_bold, "PHASE", 9.40, 45.800, 0.003528, "#222222", "PHASE Knob Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "STRETCH", 41.40, 45.800, 0.003528, "#222222", "STRETCH Knob Label", pt_size=10.0))

    # Zone 3: CV Attenuverter Trimpots (3 Columns: 9.40, 25.40, 41.40 mm)
    # Attenuverter Row 1: FREQ, X, Y (Center Y = 70.00, label Y = 66.200)
    svg_parts.append(render_qs_text(ddin_cond, "FREQ", 9.40, 66.200, 0.002822, "#222222", "FREQ CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "X", 25.40, 66.200, 0.002822, "#222222", "X Ratio CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y", 41.40, 66.200, 0.002822, "#222222", "Y Ratio CV Trim Label", pt_size=8.0))

    # Attenuverter Row 2: FM, PHASE, STRETCH (Center Y = 79.50, label Y = 75.700)
    svg_parts.append(render_qs_text(ddin_cond, "FM", 9.40, 75.700, 0.002822, "#222222", "FM CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "PHASE", 25.40, 75.700, 0.002822, "#222222", "PHASE CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "STRETCH", 41.40, 75.700, 0.002822, "#222222", "STRETCH CV Trim Label", pt_size=8.0))

    # Zone 4: I/O Jacks
    # Jack Row 1 (Inputs): FREQ, X, Y (Center Y = 94.50, label Y = 89.200)
    svg_parts.append(render_qs_text(ddin_cond, "FREQ", 9.40, 89.200, 0.002822, "#222222", "FREQ Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "X", 25.40, 89.200, 0.002822, "#222222", "X Ratio Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y", 41.40, 89.200, 0.002822, "#222222", "Y Ratio Jack Label", pt_size=8.0))

    # Jack Row 2 (Inputs): FM, PHASE, STRETCH (Center Y = 106.00, label Y = 100.800)
    svg_parts.append(render_qs_text(ddin_cond, "FM", 9.40, 100.800, 0.002822, "#222222", "FM Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "PHASE", 25.40, 100.800, 0.002822, "#222222", "PHASE Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "STRETCH", 41.40, 100.800, 0.002822, "#222222", "STRETCH Jack Label", pt_size=8.0))

    # Jack Row 3 (Sync & Outputs): SYNC IN, X, Y, SYNC OUT (Center Y = 118.00)
    svg_parts.append(render_qs_text(ddin_cond, "SYNC IN", 7.40, 112.800, 0.002822, "#222222", "SYNC IN Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "X", 19.40, 112.800, 0.002822, "#222222", "X OUT Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y", 31.40, 112.800, 0.002822, "#222222", "Y OUT Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "SYNC OUT", 43.40, 112.800, 0.002822, "#222222", "SYNC OUT Jack Label", pt_size=8.0))

    svg_parts.append('</svg>')

    os.makedirs('res', exist_ok=True)
    svg_path = 'res/Lisa.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Lisa', "\n".join(svg_parts) + "\n")
    print(f"Generated {svg_path} successfully.")

    # Render verification bitmap (95 x 240 at 4x resolution = 380 x 960)
    verify_png = 'scratch/lisa_verify.png'
    cairosvg.svg2png(url=svg_path, write_to=verify_png, output_width=95 * 4, output_height=240 * 4)

    # Render MetaModule asset (95 x 240)
    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url=svg_path, write_to='metamodule/assets/Lisa.png', output_width=95, output_height=240)
    print("Rendered metamodule/assets/Lisa.png successfully.")

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (95 * 4) / panel_w

    # Knobs at Y = 21.59, 37.00, 52.50 mm (radius ~ 4.75 mm, centered at 9.40 and 41.40 mm)
    kr = 4.75 * r_px
    for ky in [21.59, 37.00, 52.50]:
        for kx in [9.40, 41.40]:
            draw.ellipse([kx * r_px - kr, ky * r_px - kr, kx * r_px + kr, ky * r_px + kr], outline='#ffaa00', width=2)

    # Range Button at center X = 25.40 mm with illuminated ring (R = 4.12 mm, W = 1.40 mm)
    btn_r = 2.60 * r_px
    draw.ellipse([25.40 * r_px - btn_r, 21.59 * r_px - btn_r,
                  25.40 * r_px + btn_r, 21.59 * r_px + btn_r],
                 outline='#f0e442', width=2)
    ring_r = 4.12 * r_px
    draw.ellipse([25.40 * r_px - ring_r, 21.59 * r_px - ring_r,
                  25.40 * r_px + ring_r, 21.59 * r_px + ring_r],
                 outline='#d35fb7', width=2)

    # Trimpots: 3 Columns (9.40, 25.40, 41.40 mm at Y = 70.00 and 79.50 mm)
    tr = 2.5 * r_px
    for ty in [70.00, 79.50]:
        for tx in [9.40, 25.40, 41.40]:
            draw.ellipse([tx * r_px - tr, ty * r_px - tr, tx * r_px + tr, ty * r_px + tr], outline='#00ff88', width=2)

    # Jacks: Row 1 (94.50 mm) & Row 2 (106.00 mm) at 9.40, 25.40, 41.40 mm
    jr = 4.15 * r_px
    for jy in [94.50, 106.00]:
        for jx in [9.40, 25.40, 41.40]:
            draw.ellipse([jx * r_px - jr, jy * r_px - jr, jx * r_px + jr, jy * r_px + jr], outline='#00e5ff', width=2)

    # Jacks: Row 3 (4 Columns: 7.40, 19.40, 31.40, 43.40 mm at Y = 118.00 mm)
    for jx in [7.40, 19.40, 31.40, 43.40]:
        draw.ellipse([jx * r_px - jr, 118.00 * r_px - jr, jx * r_px + jr, 118.00 * r_px + jr], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f"Rendered verification bitmap: {verify_png}")

if __name__ == '__main__':
    main()
