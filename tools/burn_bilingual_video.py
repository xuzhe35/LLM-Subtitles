"""Burn reviewed Chinese-English subtitles using the user's saved appearance."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import package_subtitle_video as packaging
from utils.subtitle_formatter import parse_srt

PRESET_PATH = Path(__file__).resolve().parents[1] / 'styles/bilingual-burn.default.json'


def load_preset():
    return json.loads(PRESET_PATH.read_text(encoding='utf-8'))


def ass_colour(rgb, alpha=0):
    if not re.fullmatch(r'#[0-9A-Fa-f]{6}', rgb):
        raise ValueError('Preset colours must use #RRGGBB.')
    value = rgb[1:]
    return f'&H{alpha:02X}{value[4:6]}{value[2:4]}{value[:2]}'


def render_style(preset):
    en = preset['fonts']['en']
    layout, text, box = preset['layout'], preset['text'], preset['background']
    if not 0 <= box['opacity'] <= 1:
        raise ValueError('Background opacity must be between zero and one.')
    return (
        f"FontName={en['family']},FontSize={en['size_ass']:g},"
        f"PrimaryColour={ass_colour(text['rgb'])},"
        f"OutlineColour={ass_colour(text['outline_rgb'])},"
        f"Outline={text['outline_width_ass']:g},Bold=0,Italic=0,Spacing=0,Alignment=2,"
        f"MarginV={layout['margin_v_ass']:g},MarginL={layout['margin_l_ass']:g},"
        f"MarginR={layout['margin_r_ass']:g},BorderStyle=4,"
        f"BackColour={ass_colour(box['rgb'], round((1-box['opacity'])*255))},"
        f"Shadow={box['padding_ass']:g}"
    )


def style_bilingual(bilingual, chinese, destination, preset):
    """Use the paired Chinese SRT to identify lines without language guessing."""
    source = Path(bilingual).read_text(encoding='utf-8-sig')
    blocks = re.split(r'\n\s*\n', source.strip().replace('\r\n', '\n'))
    bi, zh = parse_srt(str(bilingual)), parse_srt(str(chinese))
    if not bi or len(bi) != len(zh) or len(bi) != len(blocks):
        raise ValueError('Chinese and bilingual SRTs must have matching cue counts.')
    font = preset['fonts']['zh-Hans']
    if not re.fullmatch(r'[\w .-]+', font['family']):
        raise ValueError('Invalid Chinese font family in preset.')
    tag = f'<font face="{font["family"]}" size="{font["size_ass"]:g}">'
    rendered = []
    for index, (block, b, z) in enumerate(zip(blocks, bi, zh), 1):
        if (b['start'], b['end']) != (z['start'], z['end']):
            raise ValueError(f'Chinese/bilingual timing differs at cue {index}.')
        prefix = z['text'] + '\n'
        if not b['text'].startswith(prefix) or not b['text'][len(prefix):].strip():
            raise ValueError(f'Cue {index} must contain paired Chinese above English.')
        lines = block.splitlines()
        if len(lines) < 3 or '-->' not in lines[1]:
            raise ValueError(f'Nonstandard SRT header at cue {index}.')
        body = tag + z['text'] + '</font>\n' + b['text'][len(prefix):]
        # Reuse the original header, timestamps, words and reviewed line breaks.
        rendered.append('\n'.join(lines[:2]) + '\n' + body)
    with Path(destination).open('x', encoding='utf-8', newline='\n') as handle:
        handle.write('\n\n'.join(rendered) + '\n\n')


def burn(args):
    preset = load_preset()
    output = Path(args.output).resolve()
    styled = output.with_suffix('.render.srt')
    if output.exists() or output.with_suffix('.packaging.json').exists():
        raise FileExistsError('Use a new output name; previous deliveries are preserved.')
    output.parent.mkdir(parents=True, exist_ok=True)
    reviewed = [Path(args.bilingual).resolve(), Path(args.chinese).resolve()]
    input_hashes = {str(p): packaging.sha256(p) for p in reviewed}
    preset_hash = packaging.sha256(PRESET_PATH)
    style_bilingual(*reviewed, styled, preset)
    en, cn, box = preset['fonts']['en'], preset['fonts']['zh-Hans'], preset['background']
    font_file = packaging.find_burn_font_file(cn['family'])
    if not font_file:
        raise RuntimeError('The saved Chinese font is unavailable; verify installed fonts first.')
    options = argparse.Namespace(
        mode='burn', video=args.video, subtitle=[str(styled)], output=str(output),
        timeline=args.timeline, language=None, title=None, ffmpeg=args.ffmpeg,
        font=en['family'], font_file=str(font_file), font_size=en['size_ass'],
        burn_style='soft-gray-box', box_opacity=box['opacity'], box_padding=box['padding_ass'],
        outline_width=preset['text']['outline_width_ass'], crf=args.crf, preset=args.preset,
        video_bitrate_kbps=None, passes=1,
    )
    original_style = packaging.burn_style
    try:
        packaging.burn_style = lambda unused: render_style(preset)
        result = packaging.package(options)
    finally:
        packaging.burn_style = original_style
    if {str(p): packaging.sha256(p) for p in reviewed} != input_hashes:
        raise RuntimeError('A reviewed subtitle changed during packaging.')
    report_path = Path(result['report'])
    report = json.loads(report_path.read_text())
    report['background_box']['rgb'] = box['rgb']
    report['font']['languages'] = preset['fonts']
    report['saved_bilingual_style'] = {'path': str(PRESET_PATH), 'sha256': preset_hash,
                                       'name': preset['name']}
    report['reviewed_subtitle_sha256'] = input_hashes
    report['reviewed_wording_timing_and_line_breaks_preserved'] = True
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', required=True)
    parser.add_argument('--bilingual', required=True, help='Reviewed Chinese-above-English SRT.')
    parser.add_argument('--chinese', required=True, help='Paired Chinese-only SRT with the same cues.')
    parser.add_argument('--timeline', required=True, choices=['youtube-source', 'recording-elapsed'])
    parser.add_argument('--output', required=True)
    parser.add_argument('--ffmpeg')
    parser.add_argument('--crf', type=int, default=18)
    parser.add_argument('--preset', default='fast', choices=['ultrafast', 'superfast', 'veryfast', 'faster', 'fast', 'medium', 'slow'])
    try:
        print(json.dumps(burn(parser.parse_args()), ensure_ascii=False, indent=2))
    except Exception as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
