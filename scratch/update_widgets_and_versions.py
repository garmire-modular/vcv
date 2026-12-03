#!/usr/bin/env python3
"""
Phase 3:
1. Replace stock VCV Rack RoundBlackKnob / Trimpot / PJ301MPort widgets with
   garmire::GarmireKnob / garmire::GarmireTrimpot / garmire::GarmirePort across all active C++ files.
2. Add display-only `Module version: N.NN` to every module's appendContextMenu().
"""

import os
import re

VERSION_MAP = {
    'Panopticon': '1.01', 'Crissy': '1.01', 'Aionidion': '1.01', 'Aiona': '1.01',
    'Octavia': '1.01', 'Randi': '1.01', 'Hecate': '1.01', 'Ildacord': '1.01',
    'Tripotica': '1.01', 'SwapXL': '1.01',
    'Panopia': '1.02', 'Annette': '1.02', 'Grainne': '1.02', 'Lain': '1.02',
    'Eris': '1.04', 'Aion': '1.04', 'Beatrice': '1.04', 'Ilda': '1.04',
    'Salus': '1.07',
    'Silvia': '1.11',
    'Reverie': '1.12',
    'Ziggy': '1.14',
    'Joy': '1.51',
    'Serqet': '1.64',
    'Chromance': '2.01', 'Ants': '2.01', 'HsvRgb': '2.01', 'OklchRgb': '2.01',
    'Rgb': '2.01', 'Instability': '2.01', 'Scale': '2.01', 'Position': '2.01',
    'Rotate': '2.01', 'Spin': '2.01', 'Fold': '2.01', 'Stretch': '2.01',
    'Shear': '2.01', 'Smooth': '2.01', 'Wiggle': '2.01', 'Crest': '2.01',
    'Quake': '2.01', 'Steps': '2.01', 'Copycat': '2.01', 'Petals': '2.01',
    'Knots': '2.01', 'Vortex': '2.01', 'Trough': '2.01', 'Switch': '2.01',
    'Route': '2.01', 'SumMult': '2.01', 'SwitchXL': '2.01', 'RouteXL': '2.01',
    'SumMixXL': '2.01', 'Andxy': '2.01', 'Orxy': '2.01', 'Xorxy': '2.01',
    'ChopXL': '2.01', 'Rescale': '2.01', 'Bleed': '2.01', 'Eunice': '2.01',
    'SteppedSlew': '2.01', 'BitMorton': '2.01', 'BitReverse': '2.01',
    'BitTranspose': '2.01', 'BitValanche': '2.01', 'BitPermute': '2.01',
    'BitGrayBin': '2.01', 'BitGalois': '2.01', 'Bitomata': '2.01',
    'BitHamming': '2.01', 'RgbIVca': '2.01', 'Matrix3x3': '2.01',
    'Ampara': '2.01', 'Georgia': '2.01',
    'Lisa': '2.02', 'Daisy': '2.02', 'Circe': '2.02', 'Maude': '2.02',
    'Polly': '2.09',
}

def replace_stock_widgets(txt):
    txt = re.sub(r'(createParam(?:Centered)?<)\s*RoundBlackKnob\s*(>)', r'\1garmire::GarmireKnob\2', txt)
    txt = re.sub(r'(createParam(?:Centered)?<)\s*Trimpot\s*(>)', r'\1garmire::GarmireTrimpot\2', txt)
    txt = re.sub(r'(create(?:Input|Output)(?:Centered)?<)\s*PJ301MPort\s*(>)', r'\1garmire::GarmirePort\2', txt)
    return txt

def insert_version_in_context_menu(txt, version_str):
    if 'addModuleVersionMenuItem' in txt:
        return txt
    m = re.search(r'void\s+appendContextMenu\s*\(\s*(?:(?:rack::)?ui::)?Menu\s*\*\s*(\w+)\s*\)\s*override\s*\{', txt)
    if not m:
        raise RuntimeError('appendContextMenu not found')
    menu_var = m.group(1)
    idx = m.end()
    depth = 1
    pos = idx
    while pos < len(txt) and depth > 0:
        if txt[pos] == '{':
            depth += 1
        elif txt[pos] == '}':
            depth -= 1
        pos += 1
    if depth != 0:
        raise RuntimeError('Unbalanced braces in appendContextMenu')
    close_brace = pos - 1
    # Determine indentation of closing brace
    line_start = txt.rfind('\n', 0, close_brace) + 1
    closing_indent = txt[line_start:close_brace]
    body_indent = closing_indent + ('\t' if '\t' in closing_indent or '\t' in txt[idx:close_brace] else '    ')
    insertion = f'\n{body_indent}garmire::addModuleVersionMenuItem({menu_var}, "{version_str}");\n{closing_indent}'
    return txt[:line_start] + insertion + txt[close_brace:]

def update_bitmodules(txt):
    txt = replace_stock_widgets(txt)
    if 'std::string moduleVersion;' not in txt:
        txt = txt.replace(
            'std::string slugName;',
            'std::string slugName;\n\tstd::string moduleVersion = "2.01";'
        )
        txt = txt.replace(
            'BaseBitWidget(BaseBitModule* module, const char* svgPath) {',
            'BaseBitWidget(BaseBitModule* module, const char* svgPath, const char* versionStr = "2.01") : moduleVersion(versionStr ? versionStr : "2.01") {'
        )
    if 'addModuleVersionMenuItem' not in txt:
        m = re.search(r'void\s+appendContextMenu\s*\(\s*Menu\s*\*\s*menu\s*\)\s*override\s*\{', txt)
        idx = m.end()
        depth = 1
        pos = idx
        while pos < len(txt) and depth > 0:
            if txt[pos] == '{': depth += 1
            elif txt[pos] == '}': depth -= 1
            pos += 1
        close_brace = pos - 1
        line_start = txt.rfind('\n', 0, close_brace) + 1
        txt = txt[:line_start] + '\n\t\tgarmire::addModuleVersionMenuItem(menu, moduleVersion.c_str());\n\t' + txt[close_brace:]
    # Also pass explicit version in each Bit*Widget constructor
    for slug in ['BitMorton', 'BitReverse', 'BitTranspose', 'BitValanche', 'BitPermute', 'BitGrayBin', 'BitGalois', 'Bitomata', 'BitHamming']:
        ver = VERSION_MAP[slug]
        txt = txt.replace(
            f': BaseBitWidget(module, "res/{slug}.svg")',
            f': BaseBitWidget(module, "res/{slug}.svg", "{ver}")'
        )
    return txt

def main():
    with open('Makefile', 'r', encoding='utf-8') as f:
        srcs = re.findall(r'^SOURCES\s*\+=\s*(src/.*\.cpp)', f.read(), re.M)

    updated = 0
    for s in srcs:
        base = os.path.basename(s)
        if base == 'plugin.cpp':
            continue
        with open(s, 'r', encoding='utf-8') as f:
            orig = f.read()

        if base == 'BitModules.cpp':
            new_txt = update_bitmodules(orig)
        else:
            slug = base[:-4]
            if slug not in VERSION_MAP:
                raise RuntimeError(f'Missing version mapping for {slug}')
            new_txt = replace_stock_widgets(orig)
            new_txt = insert_version_in_context_menu(new_txt, VERSION_MAP[slug])

        if new_txt != orig:
            with open(s, 'w', encoding='utf-8') as f:
                f.write(new_txt)
            updated += 1
            print(f'[UPDATED] {s}')

    print(f'\nTotal C++ files updated in Phase 3: {updated}')

if __name__ == '__main__':
    main()
