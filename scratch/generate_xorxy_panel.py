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
import os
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

try:
    import cairocffi
    cairo_dll = os.path.join(msys_bin, 'libcairo-2.dll')
    if os.path.exists(cairo_dll):
        cairocffi.cairo = cairocffi.ffi.dlopen(cairo_dll)
    import cairosvg
except Exception:
    cairosvg = None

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

def generate_3hp_logic_panel(module_slug, title_lines, out_pair1_labels, out_pair2_labels, version_str="v2.0.0"):
    node_font = ddin_bold
    qs_font = ddin_cond
    panel_w = 15.24

    # Title lines in D-DIN-Bold (12pt, scale 0.004233, baselines 5.20 and 9.20)
    base_title_scale = 12.0 * 25.4 / (72.0 * 1000.0)
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    title_scale = base_title_scale
    for t_line in title_lines:
        raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in t_line)
        if raw_w > (panel_w - 3.0):
            title_scale = min(title_scale, base_title_scale * ((panel_w - 3.0) / raw_w))

    title_block = [
        f'  <!-- Label: "{title_lines[0]}" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, title_lines[0], panel_w / 2.0, 5.200, title_scale, "#ffffff", title_lines[0]),
        f'  <!-- Label: "{title_lines[1]}" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, title_lines[1], panel_w / 2.0, 9.200, title_scale, "#ffffff", title_lines[1])
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="15.24mm" height="128.5mm" viewBox="0 0 15.24 128.5">',
        '  <!-- Panel Background: 3 HP (15.24 mm) -->',
        '  <rect width="15.24" height="128.5" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Centered 88.9mm x 1.35mm, Flush X=0) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="1.350" height="38.227" fill="#FFFFFF" stroke="none"/>',
        '    <rect x="0.000" y="58.027" width="1.350" height="50.673" fill="#0072B2" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Between IN 1 & IN 2 at Y = 41.50mm) -->',
        render_section_divider(41.50, panel_w),
        '',
        '  <!-- Delineator Line 2 (Between IN 2 & Out Pair 1 at Y = 69.00mm) -->',
        render_section_divider(69.00, panel_w),
        '',
        '  <!-- Delineator Line 3 (Between Out Pair 1 & Out Pair 2 at Y = 96.50mm) -->',
        render_section_divider(96.50, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # 8 Jack positions (all centered at x = 7.62 mm)
    jacks = [
        ("X1", 23.00),
        ("Y1", 35.50),
        ("X2", 50.50),
        ("Y2", 63.00),
        (out_pair1_labels[0], 78.00),
        (out_pair1_labels[1], 90.50),
        (out_pair2_labels[0], 105.50),
        (out_pair2_labels[1], 118.00),
    ]

    for label, y in jacks:
        svg_parts.append(render_qs_text(qs_font, label, 7.62, y - 5.70, 0.001900, "#1c1c1c", label))

    svg_parts.append('</svg>')

    os.makedirs('res', exist_ok=True)
    svg_path = f'res/{module_slug}.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Xorxy', "\n".join(svg_parts) + "\n")
    print(f"Generated {svg_path} successfully (3 HP).")

    verify_png = f'scratch/{module_slug.lower()}_verify.png'
    cairosvg.svg2png(url=svg_path, write_to=verify_png, output_width=28 * 4, output_height=240 * 4)

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (28 * 4) / 15.24
    jr = 4.15 * r_px
    cx = 7.62 * r_px
    for _, y in jacks:
        cy = y * r_px
        draw.ellipse([cx - jr, cy - jr, cx + jr, cy + jr], outline='#00e5ff', width=2)
    im.save(verify_png)
    print(f"Rendered verification bitmap with ports: {verify_png}")

def main():
    generate_3hp_logic_panel("Xorxy", ['XOR', 'XY'], ["XOR X", "XOR Y"], ["XNOR X", "XNOR Y"])

if __name__ == '__main__':
    main()
