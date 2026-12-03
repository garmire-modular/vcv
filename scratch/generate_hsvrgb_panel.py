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

def render_qs_text(font, text, center_x, baseline_y, scale, fill, comment=""):
    if ('v' in str(text) and '.' in str(text)) or 'version' in comment.lower():
        use_font = qs_reg_font
        use_scale = 0.001600
    elif font == ddin_bold:
        use_font = ddin_bold
        use_scale = scale
    elif baseline_y < 52.0:
        use_font = ddin_cond_bold
        use_scale = 10.0 * 25.4 / (72.0 * 1000.0)  # 10pt = 0.003528
    else:
        use_font = ddin_cond
        use_scale = 8.0 * 25.4 / (72.0 * 1000.0)   # 8pt = 0.002822
    
    cmap = use_font.getBestCmap()
    hmtx = use_font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * use_scale if ord(c) in cmap else 500 * use_scale for c in str(text)]
    total_w = sum(widths)
    start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(str(text), widths):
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

    # Title "HSV / HSL" in D-DIN-Bold (16pt, scale 0.005644, baseline 7.620)
    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "HSV / HSL")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        '  <!-- Label: "HSV / HSL" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, "HSV / HSL", panel_w / 2.0, 7.620, title_scale, "#ffffff", "HSV / HSL")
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
        '  <rect x="7.820" y="69.675" width="25.000" height="3.81" rx="1.0" ry="1.0" fill="#ff0000" stroke="#2c2c2c" stroke-width="0.3"/>',
        '',
        '  <!-- Delineator Line 2 (Above Attenuverters at Y = 76.00mm) -->',
        render_section_divider(76.00, panel_w),
        '',
        '  <!-- Delineator Line 3 (Above I/O Jacks at Y = 91.50mm) -->',
        render_section_divider(91.50, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # Row 1 Knob: HUE (Y = 13.070, scale = 0.003000)
    svg_parts.append(render_qs_text(qs_font, "HUE", 20.32, 13.070, 0.003000, "#1c1c1c", "HUE"))

    # Row 2 Knob: SAT (Y = 31.480, scale = 0.003000)
    svg_parts.append(render_qs_text(qs_font, "SAT", 20.32, 31.480, 0.003000, "#1c1c1c", "SAT"))

    # Row 3 Knob: VAL / LUM (Y = 49.890, scale = 0.003000)
    svg_parts.append(render_qs_text(qs_font, "VAL / LUM", 20.32, 49.890, 0.003000, "#1c1c1c", "VAL / LUM"))

    # Small & offset mode switch labels near Knob 3 (VAL) at X = 32.82mm:
    svg_parts.append(render_qs_text(qs_font, "HSV", 32.82, 53.500, 0.001800, "#2c2c2c", "HSV MODE"))
    svg_parts.append(render_qs_text(qs_font, "HSL", 32.82, 63.500, 0.001800, "#2c2c2c", "HSL MODE"))

    # Trimpot Row: HUE, SAT, VAL (Center Y = 83.000, baseline Y = 78.800, scale = 0.002000)
    svg_parts.append(render_qs_text(qs_font, "HUE", 7.82, 78.800, 0.002000, "#2c2c2c", "HUE CV"))
    svg_parts.append(render_qs_text(qs_font, "SAT", 20.32, 78.800, 0.002000, "#2c2c2c", "SAT CV"))
    svg_parts.append(render_qs_text(qs_font, "VAL", 32.82, 78.800, 0.002000, "#2c2c2c", "VAL CV"))

    # Jack Row 1 (CV Inputs): HUE, SAT, VAL (Center Y = 105.410, baseline Y = 103.910, scale = 0.002400)
    svg_parts.append(render_qs_text(qs_font, "HUE", 7.82, 103.910, 0.002400, "#2c2c2c", "HUE IN"))
    svg_parts.append(render_qs_text(qs_font, "SAT", 20.32, 103.910, 0.002400, "#2c2c2c", "SAT IN"))
    svg_parts.append(render_qs_text(qs_font, "VAL", 32.82, 103.910, 0.002400, "#2c2c2c", "VAL IN"))

    # Jack Row 2 (Outputs): R, G, B (Center Y = 116.840, baseline Y = 115.340, scale = 0.002400)
    svg_parts.append(render_qs_text(qs_font, "R", 7.82, 115.340, 0.002400, "#1c1c1c", "R OUT"))
    svg_parts.append(render_qs_text(qs_font, "G", 20.32, 115.340, 0.002400, "#1c1c1c", "G OUT"))
    svg_parts.append(render_qs_text(qs_font, "B", 32.82, 115.340, 0.002400, "#1c1c1c", "B OUT"))

    svg_parts.append('</svg>')

    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('HsvRgb', "\n".join(svg_parts) + "\n")
    print("Generated res/HsvRgb.svg successfully.")

if __name__ == '__main__':
    main()
