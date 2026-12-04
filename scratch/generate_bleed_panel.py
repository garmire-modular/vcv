import os
import re
import sys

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
    elif 'knob' in comment.lower() or 'header' in comment.lower():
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

    # Title "BLEED" in D-DIN-Bold (16pt, scale 0.005644, baseline 8.000)
    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "BLEED")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    bleed_title_block = [
        '  <!-- Label: "BLEED" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, "BLEED", panel_w / 2.0, 8.000, title_scale, "#ffffff", "BLEED")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        f'  <!-- Panel Background: 10 HP ({panel_w:.2f} mm) -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Centered 88.9mm x 1.35mm, Flush X=0) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="1.350" height="26.670" fill="#FFFFFF" stroke="none"/>',
        '    <rect x="0.000" y="46.470" width="1.350" height="35.560" fill="#882255" stroke="none"/>',
        '    <rect x="0.000" y="82.030" width="1.350" height="26.670" fill="#D55E00" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Main Controls / Attenuverters at Y = 50.50mm) -->',
        render_section_divider(50.50, panel_w),
        '',
        '  <!-- Delineator Line 2 (Attenuverters / I/O Jacks at Y = 79.60mm) -->',
        render_section_divider(79.60, panel_w),
        ''
    ]
    svg_parts.extend(bleed_title_block)
    # Knob Columns: X at 13.40 mm, Y at 37.40 mm
    kx_left = 13.40
    kx_right = 37.40
    cx_mid = 25.40

    # Knobs at Y = 18.50, 31.50, 44.50
    svg_parts.append(render_qs_text(ddin_cond_bold, "X", kx_left, 12.600, 0.003528, "#222222", "X Knob Header", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "Y", kx_right, 12.600, 0.003528, "#222222", "Y Knob Header", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "BLEED", cx_mid, 12.600, 0.003528, "#222222", "Row 1 Function Header", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "FEEDBACK", cx_mid, 25.800, 0.003528, "#222222", "Row 2 Feedback Header", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "PHASE", cx_mid, 38.800, 0.003528, "#222222", "Row 3 Phase Header", pt_size=10.0))

    # Zone 3: Trimpots (3 rows at Y = 57.00, 66.50, 76.00)
    svg_parts.append(render_qs_text(ddin_cond, "X BLEED", kx_left, 53.100, 0.002822, "#222222", "X Bleed CV Trim", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y BLEED", kx_right, 53.100, 0.002822, "#222222", "Y Bleed CV Trim", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "X FDBK", kx_left, 62.500, 0.002822, "#222222", "X Fdbk CV Trim", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y FDBK", kx_right, 62.500, 0.002822, "#222222", "Y Fdbk CV Trim", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "X PHASE", kx_left, 72.000, 0.002822, "#222222", "X Phase CV Trim", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y PHASE", kx_right, 72.000, 0.002822, "#222222", "Y Phase CV Trim", pt_size=8.0))

    # Zone 4: I/O Jacks (10 HP, 4 cols: 7.90, 19.57, 31.23, 42.90)
    col_x = [7.90, 19.57, 31.23, 42.90]

    # Jack Row 1 (Signal Inputs at Y = 86.60 mm)
    for lbl, cx in zip(["X1", "Y1", "X2", "Y2"], col_x):
        svg_parts.append(render_qs_text(ddin_cond, lbl, cx, 82.400, 0.002822, "#222222", f"{lbl} Input", pt_size=8.0))

    # Jack Row 2 (Bleed & Feedback CV at Y = 97.30 mm)
    for lbl, cx in zip(["X BLD", "Y BLD", "X FDBK", "Y FDBK"], col_x):
        svg_parts.append(render_qs_text(ddin_cond, lbl, cx, 92.800, 0.002822, "#222222", f"{lbl} CV", pt_size=8.0))

    # Jack Row 3 (Phase CV at Y = 108.00 mm, at kx_left and kx_right)
    svg_parts.append(render_qs_text(ddin_cond, "X PHASE", kx_left, 103.500, 0.002822, "#222222", "X Phase CV", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y PHASE", kx_right, 103.500, 0.002822, "#222222", "Y Phase CV", pt_size=8.0))

    # Jack Row 4 (Signal Outputs at Y = 118.70 mm)
    for lbl, cx in zip(["X1 OUT", "Y1 OUT", "X2 OUT", "Y2 OUT"], col_x):
        svg_parts.append(render_qs_text(ddin_cond, lbl, cx, 114.200, 0.002822, "#222222", f"{lbl}", pt_size=8.0))

    svg_parts.append('</svg>')

    os.makedirs('res', exist_ok=True)
    svg_path = 'res/Bleed.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Bleed', "\n".join(svg_parts) + "\n")
    print(f"Generated {svg_path} successfully (10 HP).")

    # Render verification bitmap (10 HP = 95 x 240 at 4x = 380 x 960)
    verify_png = 'scratch/bleed_verify.png'
    cairosvg.svg2png(url=svg_path, write_to=verify_png, output_width=95 * 4, output_height=240 * 4)

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (95 * 4) / panel_w

    # Knobs at Y = [18.50, 31.50, 44.50]
    kr = 4.2 * r_px
    for ky in [18.50, 31.50, 44.50]:
        draw.ellipse([kx_left * r_px - kr, ky * r_px - kr, kx_left * r_px + kr, ky * r_px + kr], outline='#ffaa00', width=2)
        draw.ellipse([kx_right * r_px - kr, ky * r_px - kr, kx_right * r_px + kr, ky * r_px + kr], outline='#ffaa00', width=2)

    # Trimpots at Y = [57.00, 66.50, 76.00]
    tr = 2.4 * r_px
    for ty in [57.00, 66.50, 76.00]:
        draw.ellipse([kx_left * r_px - tr, ty * r_px - tr, kx_left * r_px + tr, ty * r_px + tr], outline='#00ff88', width=2)
        draw.ellipse([kx_right * r_px - tr, ty * r_px - tr, kx_right * r_px + tr, ty * r_px + tr], outline='#00ff88', width=2)

    # Jacks
    jr = 4.15 * r_px
    for cx in col_x:
        draw.ellipse([cx * r_px - jr, 86.60 * r_px - jr, cx * r_px + jr, 86.60 * r_px + jr], outline='#00e5ff', width=2)
        draw.ellipse([cx * r_px - jr, 97.30 * r_px - jr, cx * r_px + jr, 97.30 * r_px + jr], outline='#00e5ff', width=2)
        draw.ellipse([cx * r_px - jr, 118.70 * r_px - jr, cx * r_px + jr, 118.70 * r_px + jr], outline='#00e5ff', width=2)
    for cx in [kx_left, kx_right]:
        draw.ellipse([cx * r_px - jr, 108.00 * r_px - jr, cx * r_px + jr, 108.00 * r_px + jr], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f"Rendered verification bitmap: {verify_png}")

if __name__ == '__main__':
    main()
