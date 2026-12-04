import os
import re
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
import pathops

ddin_bold = TTFont('res/D-DIN-Bold.otf')
ddin_cond_bold = TTFont('res/D-DINCondensed-Bold.otf')
ddin_cond = TTFont('res/D-DINCondensed.otf')
qs_reg_font = TTFont('res/Quicksand-Regular.ttf')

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
    widths = [hmtx[cmap[ord(c)]][0] * use_scale if ord(c) in cmap else 500 * use_scale for c in text]
    total_w = sum(widths)
    start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(text, widths):
        if c != ' ':
            pd = get_simplified_glyph_path(use_font, c)
            res.append(f'    <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({use_scale:.6f}, {-use_scale:.6f})"><path d="{pd}" fill="{fill}"/></g>')
        curr += w
    return "\n".join(res)

def main():
    panel_w = 30.48
    title_scale = 16.0 * 25.4 / (72.0 * 1000.0)

    # Title "ANTS" in D-DIN-Bold (16pt, scale 0.005644, baseline 8.000)
    ants_title_block = [
        '  <!-- Label: "ANTS" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, "ANTS", panel_w / 2.0, 8.000, title_scale, "#ffffff", "ANTS")
    ]

    # Version tag "v2.0.0"
    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="30.48mm" height="128.5mm" viewBox="0 0 30.48 128.5">',
        '  <!-- Panel Background: 6 HP -->',
        '  <rect width="30.48" height="128.5" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Centered 88.9mm x 1.35mm, Flush X=0) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="1.350" height="16.002" fill="#FFFFFF" stroke="none"/>',
        '    <rect x="0.000" y="35.802" width="1.350" height="44.450" fill="#442288" stroke="none"/>',
        '    <rect x="0.000" y="80.252" width="1.350" height="28.448" fill="#FF8866" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Main Controls / Attenuverters) -->',
        render_section_divider(45.50, panel_w),
        '',
        '  <!-- Delineator Line 2 (Attenuverters / I/O Jacks) -->',
        render_section_divider(69.50, panel_w),
        ''
    ]
    svg_parts.extend(ants_title_block)
    # Top Knobs Row 1 Labels (Y = 12.500): COUNT (X=7.62) & LENGTH (X=22.86)
    svg_parts.append(render_qs_text(ddin_cond_bold, "COUNT", 7.62, 12.500, 0.003528, "#222222", "COUNT Knob", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "LENGTH", 22.86, 12.500, 0.003528, "#222222", "LENGTH Knob", pt_size=10.0))

    # Knob Row 2 Labels (Y = 30.500): POS (X=7.62) & VAR (X=22.86)
    svg_parts.append(render_qs_text(ddin_cond_bold, "POS", 7.62, 30.500, 0.003528, "#222222", "POS Knob", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "VAR", 22.86, 30.500, 0.003528, "#222222", "VAR Knob", pt_size=10.0))

    # Trimpot Row 1 Labels (Y = 48.800, 8pt): COUNT & LENGTH
    svg_parts.append(render_qs_text(ddin_cond, "COUNT", 7.62, 48.800, 0.002822, "#222222", "COUNT Trim", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "LENGTH", 22.86, 48.800, 0.002822, "#222222", "LENGTH Trim", pt_size=8.0))

    # Trimpot Row 2 Labels (Y = 59.300, 8pt): POS & VAR
    svg_parts.append(render_qs_text(ddin_cond, "POS", 7.62, 59.300, 0.002822, "#222222", "POS Trim", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "VAR", 22.86, 59.300, 0.002822, "#222222", "VAR Trim", pt_size=8.0))

    # I/O Jacks (uniform 13.00mm pitch: 78.50, 91.50, 104.50, 117.50; explicit per-jack labels)
    svg_parts.append(render_qs_text(ddin_cond, "X IN", 7.62, 73.700, 0.002822, "#222222", "X IN", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y IN", 22.86, 73.700, 0.002822, "#222222", "Y IN", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "COUNT", 7.62, 86.700, 0.002822, "#222222", "COUNT CV", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "LENGTH", 22.86, 86.700, 0.002822, "#222222", "LENGTH CV", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "POS", 7.62, 99.700, 0.002822, "#222222", "POS CV", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "VAR", 22.86, 99.700, 0.002822, "#222222", "VAR CV", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "X OUT", 7.62, 112.700, 0.002822, "#222222", "X OUT", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y OUT", 22.86, 112.700, 0.002822, "#222222", "Y OUT", pt_size=8.0))

    svg_parts.append('</svg>\n')

    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Ants', "\n".join(svg_parts) + "\n")

if __name__ == '__main__':
    main()
