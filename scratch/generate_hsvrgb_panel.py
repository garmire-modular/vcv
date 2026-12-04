import os
import re
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
import pathops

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
    panel_w = 40.64
    panel_h = 128.50

    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)  # 0.005644
    knob_scale = 10.0 * 25.4 / (72.0 * 1000.0)        # 0.003528
    trim_scale = 8.0 * 25.4 / (72.0 * 1000.0)         # 0.002822

    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "HSV / HSL")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        render_text(ddin_bold, "HSV / HSL", panel_w / 2.0, 8.000, title_scale, "#ffffff", "HSV / HSL")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        '  <!-- Panel Background: 8 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Centered 88.9mm x 1.35mm, Flush X=0) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="1.350" height="35.560" fill="#1A1A1A" stroke="none"/>',
        '    <rect x="0.000" y="55.360" width="1.350" height="16.002" fill="#B8A0E8" stroke="none"/>',
        '    <rect x="0.000" y="71.362" width="1.350" height="23.114" fill="#D55E00" stroke="none"/>',
        '    <rect x="0.000" y="94.476" width="1.350" height="14.224" fill="#EBEC72" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Above Color Preview Swatch at Y = 66.00mm) -->',
        render_section_divider(66.00, panel_w),
        '',
        '  <!-- Color Display Swatch (25.00mm x 3.81mm [0.15in] at center Y = 71.58mm) -->',
        '  <rect x="7.820" y="69.675" width="25.000" height="3.81" rx="1.0" ry="1.0" fill="#ff0000" stroke="#222222" stroke-width="0.3"/>',
        '',
        '  <!-- Delineator Line 2 (Above Attenuverters at Y = 76.00mm) -->',
        render_section_divider(76.00, panel_w),
        '',
        '  <!-- Delineator Line 3 (Above I/O Jacks at Y = 91.50mm) -->',
        render_section_divider(91.50, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # Main Knobs (D-DINCondensed-Bold 10pt)
    svg_parts.append(render_text(ddin_cond_bold, "HUE", 20.32, 13.070, knob_scale, "#222222", "HUE"))
    svg_parts.append(render_text(ddin_cond_bold, "SAT", 20.32, 31.480, knob_scale, "#222222", "SAT"))
    svg_parts.append(render_text(ddin_cond_bold, "VAL / LUM", 20.32, 49.890, knob_scale, "#222222", "VAL / LUM"))

    # Mode switch labels at X = 32.82mm (D-DINCondensed 8pt)
    svg_parts.append(render_text(ddin_cond, "HSV", 32.82, 53.000, trim_scale, "#222222", "HSV MODE"))
    svg_parts.append(render_text(ddin_cond, "HSL", 32.82, 64.000, trim_scale, "#222222", "HSL MODE"))

    # Trimpot Row: HUE, SAT, VAL (Center Y = 83.000, baseline Y = 78.800, 8pt)
    svg_parts.append(render_text(ddin_cond, "HUE", 7.82, 78.800, trim_scale, "#222222", "HUE CV"))
    svg_parts.append(render_text(ddin_cond, "SAT", 20.32, 78.800, trim_scale, "#222222", "SAT CV"))
    svg_parts.append(render_text(ddin_cond, "VAL", 32.82, 78.800, trim_scale, "#222222", "VAL CV"))

    # Jack Row 1 (CV Inputs): HUE, SAT, VAL (Center Y = 105.410, baseline Y = 100.410 = -5.00mm, 8pt)
    svg_parts.append(render_text(ddin_cond, "HUE", 7.82, 100.410, trim_scale, "#222222", "HUE IN"))
    svg_parts.append(render_text(ddin_cond, "SAT", 20.32, 100.410, trim_scale, "#222222", "SAT IN"))
    svg_parts.append(render_text(ddin_cond, "VAL", 32.82, 100.410, trim_scale, "#222222", "VAL IN"))

    # Jack Row 2 (Outputs): R, G, B (Center Y = 116.840, baseline Y = 111.840 = -5.00mm, 8pt)
    svg_parts.append(render_text(ddin_cond, "R", 7.82, 111.840, trim_scale, "#222222", "R OUT"))
    svg_parts.append(render_text(ddin_cond, "G", 20.32, 111.840, trim_scale, "#222222", "G OUT"))
    svg_parts.append(render_text(ddin_cond, "B", 32.82, 111.840, trim_scale, "#222222", "B OUT"))

    svg_parts.append('</svg>')

    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('HsvRgb', "\n".join(svg_parts) + "\n")
    print("Generated res/HsvRgb.svg successfully.")

if __name__ == '__main__':
    main()
