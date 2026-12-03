#!/usr/bin/env python3
"""
Batch-update all Garmire panel generator scripts:
1. Remove rendered faceplate version tags (version moves to right-click menu).
2. Upgrade all section dividers to ANNETTE right-aligned 80% two-shade 0.150mm rect pairs.
"""

import glob
import os
import re

HELPER_CODE = '''
def render_section_divider(center_y, panel_w, hi_color='#999999', sh_color='#5e5e5e'):
    divider_w = panel_w * 0.80
    x_start = panel_w - divider_w
    top_y = center_y - 0.150
    bot_y = center_y
    return (
        f'  <!-- Section Divider at Center Y = {center_y:.2f}mm (Width = {divider_w:.3f}mm, Right-Aligned) -->\\n'
        f'  <g>\\n'
        f'    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}" />\\n'
        f'    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}" />\\n'
        f'  </g>'
    )
'''

def detect_panel_w_expr(content):
    if re.search(r'\bpanel_w\s*=', content):
        return 'panel_w'
    if re.search(r'\bW\s*=', content):
        return 'W'
    m = re.search(r'<svg[^>]+width="([0-9.]+)mm"', content)
    if m:
        return m.group(1)
    return '30.48'

def remove_version_tags(fname, content):
    orig = content

    # 1. Reverie special case
    if fname == 'generate_reverie_panel.py':
        content = re.sub(r'[ \t]*ver_d\s*=\s*text_to_svg_path\(VERSION[^\n]*\n', '', content)
        content = re.sub(r'[ \t]*svg\.append\(f\'\s*<path d="\{ver_d\}"[^\n]*\n', '', content)
        return content

    # 2. Direct render_text*(..., 'v...', ...) inside svg/svg_parts lists
    # e.g. render_text_right(quicksand, 'v1.0.1', ...),
    content = re.sub(
        r'^[ \t]*render_text(?:_right|_centered)?\([^\n]*[\'"]v\d+\.\d+\.\d+[\'"][^\n]*\n',
        '',
        content,
        flags=re.MULTILINE
    )
    # e.g. render_text(qs_reg_font, "v1.0.3", ...),
    content = re.sub(
        r'^[ \t]*render_text\([^\n]*[\'"]v\d+\.\d+\.\d+[\'"][^\n]*\n',
        '',
        content,
        flags=re.MULTILINE
    )

    # 3. svg.append(render_text(..., 'v1.0.0', ...))
    content = re.sub(
        r'^[ \t]*(?:svg|svg_parts)\.append\(render_text\([^\n]*[\'"]v\d+\.\d+\.\d+[\'"][^\n]*\)\)\s*\n',
        '',
        content,
        flags=re.MULTILINE
    )

    # 4. xxx_version_block = [ ... ] + svg_parts.extend(xxx_version_block)
    content = re.sub(
        r'^[ \t]*\w*version_block\s*=\s*\[\s*\n(?:[^\]]*\n)*?[ \t]*\]\s*\n',
        '',
        content,
        flags=re.MULTILINE
    )
    content = re.sub(
        r'^[ \t]*svg_parts\.extend\(\w*version_block\)\s*\n',
        '',
        content,
        flags=re.MULTILINE
    )

    return content

def upgrade_dividers(fname, content):
    # Skip non-divider decorative lines
    skip_line_files = {'generate_serqet_panel.py'}
    if fname in skip_line_files:
        return content

    # Beatrice: align existing rects around delineator_y center
    if fname == 'generate_beatrice_panel.py':
        content = content.replace('y="{delineator_y:.3f}"', 'y="{delineator_y - 0.150:.3f}"')
        content = content.replace('y="{delineator_y + 0.150:.3f}"', 'y="{delineator_y:.3f}"')
        return content

    # Eris: align 0.81 -> 0.80
    if fname == 'generate_eris_panel.py':
        content = content.replace('divider_w = panel_w * 0.81', 'divider_w = panel_w * 0.80')
        return content

    # Hecate, Octavia, Randi, Salus: two <line ... stroke-width="0.150" /> -> two <rect ... height="0.150" />
    if fname == 'generate_hecate_panel.py':
        content = re.sub(
            r"svg\.append\(f'  <line x1=\"\{delin_x_start:\.3f\}\" y1=\"\{(delin[12]_y):\.(?:3f)\}\" x2=\"\{panel_w:\.3f\}\" y2=\"\{\1:\.3f\}\" stroke=\"\{hi_color\}\" stroke-width=\"0\.150\"/>'\)\s*\n"
            r"[ \t]*svg\.append\(f'  <line x1=\"\{delin_x_start:\.3f\}\" y1=\"\{\1 \+ 0\.150:\.3f\}\" x2=\"\{panel_w:\.3f\}\" y2=\"\{\1 \+ 0\.150:\.3f\}\" stroke=\"\{sh_color\}\" stroke-width=\"0\.150\"/>'\)",
            lambda m: (
                f"svg.append(f'  <rect x=\"{{delin_x_start:.3f}}\" y=\"{{{m.group(1)} - 0.150:.3f}}\" width=\"{{panel_w - delin_x_start:.3f}}\" height=\"0.150\" fill=\"{{hi_color}}\" />')\n"
                f"    svg.append(f'  <rect x=\"{{delin_x_start:.3f}}\" y=\"{{{m.group(1)}:.3f}}\" width=\"{{panel_w - delin_x_start:.3f}}\" height=\"0.150\" fill=\"{{sh_color}}\" />')"
            ),
            content
        )
        return content

    if fname in ('generate_octavia_panel.py', 'generate_randi_panel.py', 'generate_salus_panel.py'):
        content = re.sub(
            r"svg\.append\(f'  <line x1=\"\{delin_start_x:\.3f\}\" y1=\"\{delin_y - 0\.075:\.3f\}\" x2=\"\{delin_end_x:\.3f\}\" y2=\"\{delin_y - 0\.075:\.3f\}\" stroke=\"\{hi_color\}\" stroke-width=\"0\.150\" />'\)\s*\n"
            r"[ \t]*svg\.append\(f'  <line x1=\"\{delin_start_x:\.3f\}\" y1=\"\{delin_y \+ 0\.075:\.3f\}\" x2=\"\{delin_end_x:\.3f\}\" y2=\"\{delin_y \+ 0\.075:\.3f\}\" stroke=\"\{sh_color\}\" stroke-width=\"0\.150\" />'\)",
            "svg.append(f'  <rect x=\"{delin_start_x:.3f}\" y=\"{delin_y - 0.150:.3f}\" width=\"{delin_end_x - delin_start_x:.3f}\" height=\"0.150\" fill=\"{hi_color}\" />')\n"
            "    svg.append(f'  <rect x=\"{delin_start_x:.3f}\" y=\"{delin_y:.3f}\" width=\"{delin_end_x - delin_start_x:.3f}\" height=\"0.150\" fill=\"{sh_color}\" />')",
            content
        )
        return content

    # Standard old <line ... stroke="#999999" stroke-width="0.176"/> inside svg_parts
    line_pat = re.compile(
        r"([ \t]*)f?['\"]\s*<line\s+[^>]*y1=\"([0-9.]+)\"[^>]*stroke=\"#999999\"[^>]*stroke-width=\"0\.176\"[^>]*/?>['\"](,?)"
    )
    if not line_pat.search(content):
        return content

    w_expr = detect_panel_w_expr(content)

    # Inject helper function before first 'def ' (or before 'def main' / 'def generate_')
    if 'def render_section_divider' not in content:
        m_def = re.search(r'^def\s+', content, flags=re.MULTILINE)
        if m_def:
            content = content[:m_def.start()] + HELPER_CODE.lstrip('\n') + '\n' + content[m_def.start():]
        else:
            content = HELPER_CODE + '\n' + content

    def repl(m):
        indent = m.group(1)
        y_val = m.group(2)
        comma = m.group(3)
        return f"{indent}render_section_divider({y_val}, {w_expr}){comma}"

    content = line_pat.sub(repl, content)
    return content

def main():
    gens = sorted(glob.glob('scratch/generate_*panel*.py'))
    changed = 0
    for g in gens:
        fname = os.path.basename(g)
        with open(g, 'r', encoding='utf-8') as f:
            orig = f.read()
        updated = remove_version_tags(fname, orig)
        updated = upgrade_dividers(fname, updated)
        if updated != orig:
            with open(g, 'w', encoding='utf-8') as f:
                f.write(updated)
            changed += 1
            print(f'[UPDATED] {fname}')
    print(f'\nTotal panel generator scripts updated: {changed}/{len(gens)}')

if __name__ == '__main__':
    main()
