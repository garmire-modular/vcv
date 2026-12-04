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

def render_qs_text(font, text, center_x, baseline_y, scale, fill, comment="", pt_size=None):
    text_str = str(text)
    if pt_size is not None:
        use_font = font if font else ddin_cond
        use_scale = pt_size * 25.4 / (72.0 * 1000.0)
    elif font == ddin_bold:
        use_font = ddin_bold
        use_scale = scale
    elif 'knob' in comment.lower():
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
    panel_w = 60.96
    panel_h = 128.50
    version_str = "v2.0.0"

    # Title "CHOP XL" in D-DIN-Bold (16pt, scale 0.005644, baseline 7.620)
    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "CHOP XL")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        '  <!-- Label: "CHOP XL" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, "CHOP XL", panel_w / 2.0, 8.000, title_scale, "#ffffff", "CHOP XL")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        f'  <!-- Panel Background: 12 HP ({panel_w:.2f} mm) -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Centered 88.9mm x 1.35mm, Flush X=0) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="1.350" height="32.004" fill="#FFFFFF" stroke="none"/>',
        '    <rect x="0.000" y="51.804" width="1.350" height="14.224" fill="#882255" stroke="none"/>',
        '    <rect x="0.000" y="66.028" width="1.350" height="24.892" fill="#FF8866" stroke="none"/>',
        '    <rect x="0.000" y="90.920" width="1.350" height="17.780" fill="#D55E00" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Horizontal Line 1 (Between Knobs & Trim Labels at Y = 33.50mm) -->',
        render_section_divider(33.50, panel_w),
        '',
        '  <!-- Horizontal Line 2 (Between Trims & CV Inputs at Y = 53.50mm) -->',
        render_section_divider(53.50, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # 4 Control Columns (x = 7.62, 22.86, 38.10, 53.34 mm)
    ctrl_x = [7.62, 22.86, 38.10, 53.34]
    ctrl_names = ["COUNT", "LENGTH", "POSITION", "VARIETY"]

    # Row 1: Knobs (center Y = 23.50 mm, label baseline Y = 14.50 mm)
    for name, cx in zip(ctrl_names, ctrl_x):
        svg_parts.append(render_qs_text(ddin_cond_bold, name, cx, 14.50, 0.003528, "#222222", f"Knob: {name}", pt_size=10.0))

    # Row 2: Attenuverter Trimpots (center Y = 45.50 mm, label baseline Y = 38.50 mm)
    trim_labels = ["COUNT", "LENGTH", "POS", "VAR"]
    for t_label, cx in zip(trim_labels, ctrl_x):
        svg_parts.append(render_qs_text(ddin_cond, t_label, cx, 38.50, 0.002822, "#222222", f"Trim: {t_label}", pt_size=8.0))

    # Row 3: CV Inputs (center Y = 63.00 mm, label baseline Y = 58.20 mm)
    cv_labels = ["COUNT", "LENGTH", "POS", "VAR"]
    for c_label, cx in zip(cv_labels, ctrl_x):
        svg_parts.append(render_qs_text(ddin_cond, c_label, cx, 58.20, 0.002822, "#222222", f"CV Jack: {c_label}", pt_size=8.0))

    # Row 4: Channel Headers for the 6 channels (baseline Y = 78.00 mm, aligns with XORXY Row 5)
    col_x = [6.73 + i * 9.50 for i in range(6)]
    chan_names = ["X", "Y", "R", "G", "B", "I"]
    for c_name, cx in zip(chan_names, col_x):
        svg_parts.append(render_qs_text(ddin_cond, c_name, cx, 78.00, 0.002822, "#222222", f"Channel: {c_name}", pt_size=8.0))

    # Rows 5, 6, 7: Signal Jack Rows (aligned with XORXY spacing):
    # Row 5: Input 1 (center Y = 90.50 mm, single centered label "IN 1" at baseline Y = 83.50 mm)
    # Row 6: Input 2 (center Y = 104.50 mm, single centered label "IN 2" at baseline Y = 97.50 mm)
    # Row 7: Output  (center Y = 118.00 mm, single centered label "OUT" at baseline Y = 111.50 mm)
    sig_rows = [
        ("IN 1",  90.50,  83.50),
        ("IN 2", 104.50,  97.50),
        ("OUT",  118.00, 111.50)
    ]

    all_jacks = []
    # Add CV jacks (Y = 63.00 mm)
    for cx in ctrl_x:
        all_jacks.append((cx, 63.00, 4.15))

    # Add signal jacks and single centered row labels
    for r_label, r_y, lbl_y in sig_rows:
        svg_parts.append(render_qs_text(qs_font, r_label, panel_w / 2.0, lbl_y, 0.002000, "#1c1c1c", f"Row: {r_label}"))
        for cx in col_x:
            all_jacks.append((cx, r_y, 4.15))

    # Trimpot centers (Y = 45.50 mm)
    all_trims = [(cx, 45.50, 3.25) for cx in ctrl_x]
    # Knob centers (Y = 23.50 mm)
    all_knobs = [(cx, 23.50, 5.00) for cx in ctrl_x]

    svg_parts.append('</svg>')

    os.makedirs('res', exist_ok=True)
    svg_path = 'res/ChopXL.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('ChopXL', "\n".join(svg_parts) + "\n")
    print(f"Generated {svg_path} successfully (12 HP).")

    # Render verification bitmap (12HP = 114x240 px in MetaModule, render at 4x)
    verify_png = 'scratch/chopxl_verify.png'
    cairosvg.svg2png(url=svg_path, write_to=verify_png, output_width=114 * 4, output_height=240 * 4)

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (114 * 4) / panel_w

    # Overlay knobs in orange
    for cx, cy, rad in all_knobs:
        px, py, r = cx * r_px, cy * r_px, rad * r_px
        draw.ellipse([px - r, py - r, px + r, py + r], outline='#ff9100', width=2)

    # Overlay trimpots in green
    for cx, cy, rad in all_trims:
        px, py, r = cx * r_px, cy * r_px, rad * r_px
        draw.ellipse([px - r, py - r, px + r, py + r], outline='#00e676', width=2)

    # Overlay jacks in cyan
    for cx, cy, rad in all_jacks:
        px, py, r = cx * r_px, cy * r_px, rad * r_px
        draw.ellipse([px - r, py - r, px + r, py + r], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f"Rendered verification bitmap with ports: {verify_png}")

if __name__ == '__main__':
    main()
