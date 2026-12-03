import os
import re
import sys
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
    col_a = 8.13
    col_b = 20.32
    col_c = 32.51

    # Title "EUNICE" in D-DIN-Bold (16pt, scale 0.005644, baseline 7.620)
    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "EUNICE")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        '  <!-- Label: "EUNICE" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, "EUNICE", panel_w / 2.0, 7.620, title_scale, "#ffffff", "EUNICE")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        '  <!-- Panel Background: 8 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge: Default Placeholder #5d5d5d (Centered 88.9mm, Flush X=0) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="88.900" fill="#5d5d5d" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Above Attenuverters at Y = 49.00mm) -->',
        render_section_divider(49.00, panel_w),
        '',
        '  <!-- Delineator Line 2 (Above I/O Jacks at Y = 77.00mm) -->',
        render_section_divider(77.00, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # ---------------- Zone 1 & 2: Primary Controls ----------------
    # Row 1 Labels (Baseline Y = 13.070, scale 0.0024)
    # Rate, Dist, Corr
    svg_parts.append(render_qs_text(qs_font, "RATE", col_a, 13.070, 0.002400, "#1c1c1c", "RATE"))
    svg_parts.append(render_qs_text(qs_font, "DIST", col_b, 13.070, 0.002400, "#1c1c1c", "DIST"))
    svg_parts.append(render_qs_text(qs_font, "CORR", col_c, 13.070, 0.002400, "#1c1c1c", "CORR"))

    # Row 2 Labels (Baseline Y = 32.500, scale 0.0024)
    # Slew Dest switch label above switch, Rise & Fall
    svg_parts.append(render_qs_text(qs_font, "SLEW", col_a, 32.500, 0.002400, "#1c1c1c", "SLEW"))
    svg_parts.append(render_qs_text(qs_font, "RISE", col_b, 32.500, 0.002400, "#1c1c1c", "RISE"))
    svg_parts.append(render_qs_text(qs_font, "FALL", col_c, 32.500, 0.002400, "#1c1c1c", "FALL"))

    # Switch position indicators for Slew Dest on RIGHT side: S&H (top), + (mid), T&H (bot)
    # Switch center is at x = col_a (8.13), Y = 40.00. Indicators at x = 12.80 mm
    svg_parts.append(render_qs_text(qs_font, "S&H", col_a + 4.70, 37.50, 0.001600, "#2c2c2c", "S&H POS"))
    svg_parts.append(render_qs_text(qs_font, "+", col_a + 4.70, 41.00, 0.002000, "#2c2c2c", "+ POS"))
    svg_parts.append(render_qs_text(qs_font, "T&H", col_a + 4.70, 44.50, 0.001600, "#2c2c2c", "T&H POS"))

    # ---------------- Zone 3: CV Attenuverters ----------------
    # Row 3 Trimpots (Center Y = 56.00, Baseline Y = 51.50)
    svg_parts.append(render_qs_text(qs_font, "RATE", col_a, 51.50, 0.002000, "#2c2c2c", "RATE TRIM"))
    svg_parts.append(render_qs_text(qs_font, "DIST", col_b, 51.50, 0.002000, "#2c2c2c", "DIST TRIM"))
    svg_parts.append(render_qs_text(qs_font, "CORR", col_c, 51.50, 0.002000, "#2c2c2c", "CORR TRIM"))

    # Row 4 Trimpots (Center Y = 68.00, Baseline Y = 63.50): IN, RISE, FALL
    svg_parts.append(render_qs_text(qs_font, "IN", col_a, 63.50, 0.002000, "#2c2c2c", "IN TRIM"))
    svg_parts.append(render_qs_text(qs_font, "RISE", col_b, 63.50, 0.002000, "#2c2c2c", "RISE TRIM"))
    svg_parts.append(render_qs_text(qs_font, "FALL", col_c, 63.50, 0.002000, "#2c2c2c", "FALL TRIM"))

    # ---------------- Zone 4: I/O Jacks ----------------
    # Row 5 Jacks (Center Y = 89.50, Baseline Y = 82.50)
    svg_parts.append(render_qs_text(qs_font, "IN", col_a, 82.50, 0.002200, "#1c1c1c", "IN JACK"))
    svg_parts.append(render_qs_text(qs_font, "DIST", col_b, 82.50, 0.002200, "#1c1c1c", "DIST CV"))
    svg_parts.append(render_qs_text(qs_font, "CORR", col_c, 82.50, 0.002200, "#1c1c1c", "CORR CV"))

    # Row 6 Jacks (Center Y = 103.75, Baseline Y = 96.75)
    svg_parts.append(render_qs_text(qs_font, "RATE", col_a, 96.75, 0.002200, "#1c1c1c", "RATE CV"))
    svg_parts.append(render_qs_text(qs_font, "GATE", col_b, 96.75, 0.002200, "#1c1c1c", "GATE JACK"))
    svg_parts.append(render_qs_text(qs_font, "S&H", col_c, 96.75, 0.002200, "#1c1c1c", "S&H OUT"))

    # Row 7 Jacks (Fixed Bottom Center Y = 118.00, Baseline Y = 111.00)
    svg_parts.append(render_qs_text(qs_font, "RISE", col_a, 111.00, 0.002200, "#1c1c1c", "RISE CV"))
    svg_parts.append(render_qs_text(qs_font, "FALL", col_b, 111.00, 0.002200, "#1c1c1c", "FALL CV"))
    svg_parts.append(render_qs_text(qs_font, "T&H", col_c, 111.00, 0.002200, "#1c1c1c", "T&H OUT"))

    svg_parts.append('</svg>\n')
    svg_content = "\n".join(svg_parts)

    out_file = 'res/Eunice.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Eunice', svg_content)
    print(f"Generated {out_file} successfully.")

if __name__ == '__main__':
    main()
