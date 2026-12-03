#!/usr/bin/env python3
"""
Standardizes the 11 standard 3-range + sync oscillators:
Annette, Circe, Crissy, Daisy, Eris, Grainne, Lain, Lisa, Polly, Silvia, Ziggy.
"""

import os
import re

TARGETS = [
    'Annette', 'Circe', 'Crissy', 'Daisy', 'Eris',
    'Grainne', 'Lain', 'Lisa', 'Polly', 'Silvia', 'Ziggy'
]

def find_matching_brace(txt, open_brace_idx):
    depth = 1
    pos = open_brace_idx + 1
    while pos < len(txt) and depth > 0:
        if txt[pos] == '{':
            depth += 1
        elif txt[pos] == '}':
            depth -= 1
        pos += 1
    return pos

def replace_block(txt, header_regex, replacement):
    m = re.search(header_regex, txt)
    if not m:
        raise RuntimeError(f'Pattern not found: {header_regex}')
    open_idx = txt.find('{', m.start())
    end_idx = find_matching_brace(txt, open_idx)
    # Include trailing semicolon if struct
    if end_idx < len(txt) and txt[end_idx] == ';':
        end_idx += 1
    return txt[:m.start()] + replacement + txt[end_idx:]

def update_module(slug):
    path = f'src/{slug}.cpp'
    with open(path, 'r', encoding='utf-8') as f:
        txt = f.read()

    # 1. Replace struct FreqParamQuantity : ParamQuantity { ... };
    txt = replace_block(
        txt,
        r'struct\s+FreqParamQuantity\s*:\s*ParamQuantity\s*\{',
        f'using FreqParamQuantity = garmire::freq::StandardFreqParamQuantity<{slug}, FINE_PARAM>;'
    )

    # 2. Replace calculateBaseFrequency(...) { ... }
    txt = replace_block(
        txt,
        r'float\s+calculateBaseFrequency\s*\(\s*float\s+\w+\s*,\s*float\s+\w+\s*\)(?:\s*const)?\s*\{',
        'float calculateBaseFrequency(float coarse, float fine) const {\n'
        '\t\treturn garmire::freq::calculateBaseFrequency((int)rangeMode, coarse, fine);\n'
        '\t}'
    )

    # 3. Update FREQ_PARAM and FINE_PARAM configParam defaults & tooltips
    txt = re.sub(
        r'configParam<FreqParamQuantity>\(\s*FREQ_PARAM\s*,\s*0\.f\s*,\s*1\.f\s*,\s*[^,]+,\s*"Frequency"(?:\s*,\s*"[^"]*")?\s*\);',
        'configParam<FreqParamQuantity>(FREQ_PARAM, 0.f, 1.f, 0.5f, "Frequency", "");',
        txt
    )
    txt = re.sub(
        r'configParam\(\s*FINE_PARAM\s*,\s*-1\.f\s*,\s*1\.f\s*,\s*0\.f\s*,\s*"[^"]+"\s*,\s*"%"\s*,\s*0\.f\s*,\s*10\.f\s*\);',
        'configParam(FINE_PARAM, -1.f, 1.f, 0.f, "Fine frequency", "%", 0.f, 10.f);',
        txt
    )

    # 4. Ensure onReset resets rangeMode = RANGE_LFO
    if 'void onReset' not in txt:
        txt = re.sub(
            r'(void\s+process\s*\(\s*const\s+ProcessArgs&\s+args\s*\)\s+override\s*\{)',
            'void onReset(const ResetEvent& e) override {\n'
            '\t\tModule::onReset(e);\n'
            '\t\trangeMode = RANGE_LFO;\n'
            '\t}\n\n\t\\1',
            txt,
            count=1
        )

    # 5. Decouple fine frequency from sync inside process()
    # Gate phase reset + syncTriggered + syncPulse on shouldHardResetOnSync(fineParam)
    sync_pat = re.compile(
        r'(vs\.timeSinceSync\s*=\s*0\.f;\n)'
        r'((?:\t+[^\n]+\n)+?)'
        r'(\t+vs\.syncPulse\.trigger\(1e-4f\);\n)',
        re.MULTILINE
    )
    m_sync = sync_pat.search(txt)
    if not m_sync:
        raise RuntimeError(f'Sync block not matched in {path}')
    reset_body = m_sync.group(2) + m_sync.group(3)
    # Determine indentation from vs.timeSinceSync = 0.f;
    indent = '\t\t\t\t\t'
    indented_lines = '\n'.join('\t' + l for l in reset_body.rstrip('\n').split('\n'))
    wrapped = (
        m_sync.group(1) +
        f'{indent}if (garmire::freq::shouldHardResetOnSync(fineParam)) {{\n' +
        indented_lines + '\n' +
        f'{indent}}}\n'
    )
    txt = txt[:m_sync.start()] + wrapped + txt[m_sync.end():]

    # 6. Replace f0 = (syncConnected && vs.syncPeriod > 0.f) ? (1.f / vs.syncPeriod) : defaultF0;
    f0_pat = re.compile(
        r'float\s+f0\s*=\s*\(syncConnected\s*&&\s*vs\.syncPeriod\s*>\s*0\.f\)\s*\?\s*\(1\.f\s*/\s*vs\.syncPeriod\)\s*:\s*defaultF0;'
    )
    if not f0_pat.search(txt):
        raise RuntimeError(f'f0 line not matched in {path}')
    txt = f0_pat.sub(
        'float f0 = (syncConnected && vs.syncPeriod > 0.f) ? garmire::freq::applySyncWithFine(vs.syncPeriod, fineParam) : defaultF0;',
        txt
    )

    with open(path, 'w', encoding='utf-8') as f:
        f.write(txt)
    print(f'[UPDATED] {path}')

def main():
    for slug in TARGETS:
        update_module(slug)

if __name__ == '__main__':
    main()
