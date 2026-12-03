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

def render_qs_text(font, text, center_x, baseline_y, scale, fill, comment=""):
    text_str = str(text)
    if ('v' in text_str and '.' in text_str) or 'version' in comment.lower():
        use_font = qs_reg_font
        use_scale = 0.001600
    elif font == ddin_bold:
        use_font = ddin_bold
        use_scale = scale
    elif ('knob' in comment.lower() or 'header' in comment.lower() or text_str in ['FREQ', 'PHASE', 'AMP', 'TIME', 'WIDTH', 'SLEW', 'SHAPE']) and baseline_y < 50.0:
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
    panel_w = 40.64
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
        render_qs_text(ddin_bold, "LISA", panel_w / 2.0, 7.620, title_scale, "#ffffff", "LISA")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.1f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.1f}">',
        f'  <!-- Panel Background: 8 HP -->',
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
        '  <circle cx="20.320" cy="21.590" r="4.120" fill="none" stroke="#3a3a3a" stroke-width="1.400"/>',
        ''
    ]
    svg_parts.extend(lisa_title_block)
    # Columns:
    # 2-Knob Columns: 10.82, 29.82 mm (Center = 20.32 mm)
    # 3-Column Ports & Trimpots: 8.82, 20.32, 31.82 mm (Equal 11.50 mm pitch, 8.82 mm margin)
    # 4-Column Jacks Row 3: 6.07, 15.57, 25.07, 34.57 mm (Equal 9.50 mm pitch, 6.07 mm margin)

    # Row 1 Knobs: FREQ & FINE (Knob center Y = 21.59, label Y = 14.500)
    svg_parts.append(render_qs_text(qs_font, "FREQ", 10.82, 14.500, 0.002800, "#1c1c1c", "FREQ Knob Label"))
    svg_parts.append(render_qs_text(qs_font, "FINE", 29.82, 14.500, 0.002800, "#1c1c1c", "FINE Knob Label"))

    # Row 2 Knobs: RATIO X & Y (Knob center Y = 37.00, label Y = 30.500)
    svg_parts.append(render_qs_text(qs_font, "X", 10.82, 30.500, 0.002800, "#1c1c1c", "X Ratio Knob Label"))
    svg_parts.append(render_qs_text(qs_font, "RATIO", 20.32, 30.500, 0.002800, "#1c1c1c", "RATIO Group Header"))
    svg_parts.append(render_qs_text(qs_font, "Y", 29.82, 30.500, 0.002800, "#1c1c1c", "Y Ratio Knob Label"))

    # Row 3 Knobs: PHASE & STRETCH (Knob center Y = 52.50, label Y = 45.800)
    svg_parts.append(render_qs_text(qs_font, "PHASE", 10.82, 45.800, 0.002400, "#1c1c1c", "PHASE Knob Label"))
    svg_parts.append(render_qs_text(qs_font, "STRETCH", 29.82, 45.800, 0.002200, "#1c1c1c", "STRETCH Knob Label"))

    # Zone 3: CV Attenuverter Trimpots (3 Columns: 8.82, 20.32, 31.82 mm)
    # Attenuverter Row 1: FREQ, X, Y (Center Y = 70.00, label Y = 66.200)
    svg_parts.append(render_qs_text(qs_font, "FREQ", 8.82, 66.200, 0.001800, "#2c2c2c", "FREQ CV Trim Label"))
    svg_parts.append(render_qs_text(qs_font, "X", 20.32, 66.200, 0.002200, "#2c2c2c", "X Ratio CV Trim Label"))
    svg_parts.append(render_qs_text(qs_font, "Y", 31.82, 66.200, 0.002200, "#2c2c2c", "Y Ratio CV Trim Label"))

    # Attenuverter Row 2: FM, PHASE, STRETCH (Center Y = 79.50, label Y = 75.700)
    svg_parts.append(render_qs_text(qs_font, "FM", 8.82, 75.700, 0.001800, "#2c2c2c", "FM CV Trim Label"))
    svg_parts.append(render_qs_text(qs_font, "PHASE", 20.32, 75.700, 0.001800, "#2c2c2c", "PHASE CV Trim Label"))
    svg_parts.append(render_qs_text(qs_font, "STRETCH", 31.82, 75.700, 0.001600, "#2c2c2c", "STRETCH CV Trim Label"))

    # Zone 4: I/O Jacks
    # Jack Row 1 (Inputs): FREQ, X, Y (Center Y = 94.50, label Y = 89.200)
    svg_parts.append(render_qs_text(qs_font, "FREQ", 8.82, 89.200, 0.001800, "#2c2c2c", "FREQ Jack Label"))
    svg_parts.append(render_qs_text(qs_font, "X", 20.32, 89.200, 0.002200, "#2c2c2c", "X Ratio Jack Label"))
    svg_parts.append(render_qs_text(qs_font, "Y", 31.82, 89.200, 0.002200, "#2c2c2c", "Y Ratio Jack Label"))

    # Jack Row 2 (Inputs): FM, PHASE, STRETCH (Center Y = 106.00, label Y = 100.800)
    svg_parts.append(render_qs_text(qs_font, "FM", 8.82, 100.800, 0.001800, "#2c2c2c", "FM Jack Label"))
    svg_parts.append(render_qs_text(qs_font, "PHASE", 20.32, 100.800, 0.001800, "#2c2c2c", "PHASE Jack Label"))
    svg_parts.append(render_qs_text(qs_font, "STRETCH", 31.82, 100.800, 0.001600, "#2c2c2c", "STRETCH Jack Label"))

    # Jack Row 3 (Sync & Outputs): SYNC, X, Y, SYNC (Center Y = 118.00)
    svg_parts.append(render_qs_text(qs_font, "SYNC", 6.07, 112.800, 0.001800, "#2c2c2c", "SYNC IN Jack Label"))
    svg_parts.append(render_qs_text(qs_font, "X", 15.57, 112.800, 0.002200, "#3c3c3c", "X OUT Label"))
    svg_parts.append(render_qs_text(qs_font, "Y", 25.07, 112.800, 0.002200, "#3c3c3c", "Y OUT Label"))
    svg_parts.append(render_qs_text(qs_font, "SYNC", 34.57, 112.800, 0.001800, "#2c2c2c", "SYNC OUT Jack Label"))

    svg_parts.append('</svg>')

    os.makedirs('res', exist_ok=True)
    svg_path = 'res/Lisa.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Lisa', "\n".join(svg_parts) + "\n")
    print(f"Generated {svg_path} successfully.")

    # Render verification bitmap (76 x 240 at 4x resolution = 304 x 960)
    verify_png = 'scratch/lisa_verify.png'
    cairosvg.svg2png(url=svg_path, write_to=verify_png, output_width=76 * 4, output_height=240 * 4)

    # Render MetaModule asset (76 x 240)
    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url=svg_path, write_to='metamodule/assets/Lisa.png', output_width=76, output_height=240)
    print("Rendered metamodule/assets/Lisa.png successfully.")

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (76 * 4) / panel_w

    # Knobs at Y = 21.59, 37.00, 52.50 mm (radius ~ 4.75 mm, centered at 10.82 and 29.82 mm)
    kr = 4.75 * r_px
    for ky in [21.59, 37.00, 52.50]:
        for kx in [10.82, 29.82]:
            draw.ellipse([kx * r_px - kr, ky * r_px - kr, kx * r_px + kr, ky * r_px + kr], outline='#ffaa00', width=2)

    # Range Button at center X = 20.32 mm with illuminated ring (R = 4.12 mm, W = 1.40 mm)
    btn_r = 2.60 * r_px
    draw.ellipse([20.32 * r_px - btn_r, 21.59 * r_px - btn_r,
                  20.32 * r_px + btn_r, 21.59 * r_px + btn_r],
                 outline='#f0e442', width=2)
    ring_r = 4.12 * r_px
    draw.ellipse([20.32 * r_px - ring_r, 21.59 * r_px - ring_r,
                  20.32 * r_px + ring_r, 21.59 * r_px + ring_r],
                 outline='#d35fb7', width=2)

    # Trimpots: 3 Columns (8.82, 20.32, 31.82 mm at Y = 70.00 and 79.50 mm)
    tr = 2.5 * r_px
    for ty in [70.00, 79.50]:
        for tx in [8.82, 20.32, 31.82]:
            draw.ellipse([tx * r_px - tr, ty * r_px - tr, tx * r_px + tr, ty * r_px + tr], outline='#00ff88', width=2)

    # Jacks: Row 1 (94.50 mm) & Row 2 (106.00 mm) at 8.82, 20.32, 31.82 mm
    jr = 4.15 * r_px
    for jy in [94.50, 106.00]:
        for jx in [8.82, 20.32, 31.82]:
            draw.ellipse([jx * r_px - jr, jy * r_px - jr, jx * r_px + jr, jy * r_px + jr], outline='#00e5ff', width=2)

    # Jacks: Row 3 (4 Columns: 6.07, 15.57, 25.07, 34.57 mm at Y = 118.00 mm)
    for jx in [6.07, 15.57, 25.07, 34.57]:
        draw.ellipse([jx * r_px - jr, 118.00 * r_px - jr, jx * r_px + jr, 118.00 * r_px + jr], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f"Rendered verification bitmap: {verify_png}")

if __name__ == '__main__':
    main()
