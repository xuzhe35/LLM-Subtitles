"""Optional local MP4 delivery for already-reviewed subtitles; never changes timing."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.subtitle_formatter import parse_srt


DEFAULT_BURN_FONT = 'PingFang SC' if sys.platform == 'darwin' else 'Arial'


def run(args, **kwargs):
    result = subprocess.run([str(x) for x in args], capture_output=True, text=True, **kwargs)
    if result.returncode:
        raise RuntimeError(result.stderr[-5000:] or result.stdout[-5000:])
    return result.stdout


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def find_ffmpeg(mode, explicit=None):
    candidates = [explicit] if explicit else [shutil.which('ffmpeg'), '/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg', '/usr/local/opt/ffmpeg-full/bin/ffmpeg']
    for candidate in candidates:
        if not candidate or not Path(candidate).is_file():
            continue
        if mode == 'soft' or re.search(r'\bsubtitles\s+V->V', run([candidate, '-hide_banner', '-filters'])):
            return str(Path(candidate).resolve())
    raise RuntimeError('No suitable FFmpeg found. Burn mode requires the subtitles/libass filter. On macOS, install ffmpeg-full when authorized, or provide --ffmpeg PATH.')


def probe(path, ffmpeg):
    sibling = Path(ffmpeg).with_name('ffprobe')
    binary = str(sibling) if sibling.is_file() else shutil.which('ffprobe')
    if not binary:
        raise RuntimeError('ffprobe is required to verify the media.')
    return json.loads(run([binary, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path]))


def validate_srt(path, duration):
    text = Path(path).read_text(encoding='utf-8-sig')
    cues = parse_srt(str(path))
    time_rows = re.findall(r'^\d{2,}:\d{2}:\d{2},\d{3}\s+-->\s+\d{2,}:\d{2}:\d{2},\d{3}', text, re.M)
    if not cues or len(time_rows) != len(cues):
        raise ValueError(f'Empty or malformed SRT: {path}')
    for i, cue in enumerate(cues):
        if not cue['text'].strip() or cue['start'] < 0 or cue['end'] <= cue['start']:
            raise ValueError(f'Invalid subtitle cue {i + 1}: {path}')
        if cue['end'] > duration + .05:
            raise ValueError(f'Subtitle exceeds media duration at cue {i + 1}; verify timeline before packaging: {path}')
        if i and cue['start'] < cues[i - 1]['end'] - .001:
            raise ValueError(f'Overlapping/out-of-order subtitle cue {i + 1}: {path}')
    return cues


def stream_hashes(ffmpeg, path, kind):
    if not any(stream['codec_type'] == {'a': 'audio', 'v': 'video'}[kind] for stream in probe(path, ffmpeg)['streams']):
        return []
    mapping = '0:v:0' if kind == 'v' else '0:a?'
    output = run([ffmpeg, '-v', 'error', '-i', path, '-map', mapping, '-c', 'copy', '-f', 'streamhash', '-hash', 'sha256', '-'])
    return [line.split('SHA256=', 1)[1].strip() for line in output.splitlines() if 'SHA256=' in line]


def burn_style(args):
    """Keep the text outline separate from a single translucent event background."""
    preset = getattr(args, 'burn_style', 'soft-gray-box')
    opacity = getattr(args, 'box_opacity', .30)
    padding = getattr(args, 'box_padding', 4)
    if preset not in ('soft-gray-box', 'outline'):
        raise ValueError('Unknown burn style.')
    if not 0 <= opacity <= 1 or not 0 <= padding <= 20:
        raise ValueError('Box opacity must be 0–1 and padding must be 0–20 ASS units.')
    outline = getattr(args, 'outline_width', None)
    if outline is None:
        outline = .8 if preset == 'soft-gray-box' else 1.6
    if not 0 <= outline <= 10:
        raise ValueError('Outline width must be 0–10 ASS units.')
    style = (f'FontName={args.font},FontSize={args.font_size},PrimaryColour=&H00FFFFFF,'
             f'OutlineColour=&H00000000,Outline={outline:g},Bold=0,Italic=0,'
             'Spacing=0,Alignment=2,MarginV=22,MarginL=24,MarginR=24')
    if preset == 'soft-gray-box':
        # libass BorderStyle=4 replaces the shadow with ONE box around the event,
        # retains the black glyph outline, and uses Shadow as background padding.
        # ASS alpha is inverted: 00=opaque, FF=transparent; colours are AABBGGRR.
        alpha = round((1 - opacity) * 255)
        style += f',BorderStyle=4,BackColour=&H{alpha:02X}303030,Shadow={padding:g}'
    else:
        style += ',BorderStyle=1,Shadow=0'
    return style


def find_burn_font_file(family, explicit=None):
    """Prefer the public PingFang asset over macOS's FreeType-incompatible UI face."""
    if explicit:
        path = Path(explicit).resolve()
        if not path.is_file():
            raise FileNotFoundError(f'Font file does not exist: {path}')
        if path.suffix.lower() not in ('.ttf', '.otf', '.ttc', '.dfont'):
            raise ValueError('Font file must be TTF, OTF, TTC or dfont.')
        return path
    if sys.platform == 'darwin' and family.casefold() in ('pingfang sc', 'pingfangsc-regular'):
        candidates = [Path('/System/Library/Fonts/PingFang.ttc')]
        candidates += sorted(Path('/System/Library/AssetsV2').glob('com_apple_MobileAsset_Font*/*/AssetData/PingFang.ttc'))
        return next((path for path in candidates if path.is_file()), None)
    return None


def package(args):
    video = Path(args.video).resolve()
    subtitles = [Path(p).resolve() for p in args.subtitle]
    output = Path(args.output).resolve()
    report_path = output.with_suffix('.packaging.json')
    if not video.is_file() or any(not p.is_file() for p in subtitles):
        raise FileNotFoundError('Every video/subtitle input must exist.')
    if output in [video, *subtitles] or output.exists() or report_path.exists():
        raise FileExistsError('Use a new output name; inputs and prior deliveries are never overwritten.')
    if output.suffix.lower() != '.mp4':
        raise ValueError('Output must be an MP4 file.')
    if args.mode == 'burn' and len(subtitles) != 1:
        raise ValueError('Burn mode accepts exactly one subtitle file; pass the bilingual SRT if wanted.')
    for values, label in [(args.language, 'language'), (args.title, 'title')]:
        if values and len(values) != len(subtitles):
            raise ValueError(f'Provide one --{label} for each subtitle input.')
    if not re.fullmatch(r'[\w .-]+', args.font, flags=re.UNICODE):
        raise ValueError('Font family must not contain filter/style control punctuation.')
    if not 1 <= args.font_size <= 100 or not 0 <= args.crf <= 51:
        raise ValueError('Invalid font size or CRF.')
    bitrate = getattr(args, 'video_bitrate_kbps', None)
    passes = getattr(args, 'passes', 1)
    if bitrate is not None and (args.mode != 'burn' or bitrate <= 0):
        raise ValueError('A positive video bitrate is supported only in burn mode.')
    if passes not in (1, 2) or (passes == 2 and (args.mode != 'burn' or bitrate is None)):
        raise ValueError('Two-pass encoding requires burn mode and --video-bitrate-kbps.')
    style = burn_style(args) if args.mode == 'burn' else None
    font_file = find_burn_font_file(args.font, getattr(args, 'font_file', None)) if args.mode == 'burn' else None
    ffmpeg = find_ffmpeg(args.mode, args.ffmpeg)
    info = probe(video, ffmpeg)
    duration = float(info['format']['duration'])
    if not any(s['codec_type'] == 'video' for s in info['streams']):
        raise ValueError('Input contains no video stream.')
    cues = [validate_srt(p, duration) for p in subtitles]
    inputs = [video, *subtitles, *([font_file] if font_file else [])]
    before = {str(p): sha256(p) for p in inputs}
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {'mode': args.mode, 'timeline': args.timeline, 'timing_operation': 'none', 'input_sha256': before,
              'ffmpeg': ffmpeg, 'ffmpeg_version': run([ffmpeg, '-version']).splitlines()[0],
              'output': str(output), 'input_duration_sec': duration, 'subtitle_cue_counts': [len(c) for c in cues],
              'note': 'Timeline label records the caller-verified media/subtitle match; packaging cannot prove that match.'}
    with tempfile.TemporaryDirectory(prefix='.subtitle-package-', dir=output.parent) as temp:
        stage = Path(temp)
        staged_output = stage / 'output.mp4'
        cmd = [ffmpeg, '-hide_banner', '-nostdin', '-n', '-i', str(video)]
        if args.mode == 'soft':
            for subtitle in subtitles:
                cmd += ['-i', str(subtitle)]
        cmd += ['-map', '0:v:0', '-map', '0:a?']
        if args.mode == 'soft':
            for i in range(len(subtitles)):
                cmd += ['-map', f'{i + 1}:0']
            cmd += ['-c:v', 'copy', '-c:a', 'copy', '-c:s', 'mov_text']
            for i in range(len(subtitles)):
                title = args.title[i] if args.title else subtitles[i].stem
                language = args.language[i] if args.language else 'und'
                cmd += [f'-metadata:s:s:{i}', f'language={language}', f'-metadata:s:s:{i}', f'handler_name={title}',
                        f'-disposition:s:{i}', 'default' if i == 0 else '0']
        else:
            # Relative safe filename avoids filter escaping bugs with quotes, colons,
            # Chinese paths and cloud-storage directory names. No shell is involved.
            shutil.copyfile(subtitles[0], stage / 'captions.srt')
            subtitle_filter = 'subtitles=filename=captions.srt'
            if font_file:
                (stage / 'fonts').mkdir()
                shutil.copyfile(font_file, stage / ('fonts/font' + font_file.suffix.lower()))
                subtitle_filter += ':fontsdir=fonts'
            cmd += ['-vf', f"{subtitle_filter}:force_style='{style}'", '-c:v', 'libx264']
            cmd += ['-b:v', f'{bitrate}k'] if bitrate is not None else ['-crf', str(args.crf)]
            cmd += ['-preset', args.preset, '-pix_fmt', 'yuv420p', '-c:a', 'copy']
            report['render_style'] = style
            report['font'] = {'family': args.font, 'weight': 'regular',
                              'source_file': str(font_file) if font_file else None}
            report['render_style_preset'] = getattr(args, 'burn_style', 'soft-gray-box')
            report['background_box'] = ({'rgb': '#303030', 'opacity': getattr(args, 'box_opacity', .30),
                                         'padding_ass_units': getattr(args, 'box_padding', 4),
                                         'scope': 'one rectangle per subtitle event, including all lines'}
                                        if report['render_style_preset'] == 'soft-gray-box' else None)
            report['encoder'] = {'codec': 'libx264', 'preset': args.preset, 'passes': passes}
            report['encoder'].update({'video_bitrate_kbps': bitrate} if bitrate is not None else {'crf': args.crf})
        first_pass = None
        if passes == 2:
            passlog = str(stage / 'two-pass')
            first_pass = cmd + ['-pass', '1', '-passlogfile', passlog, '-an', '-f', 'null',
                                '-progress', str(output.with_suffix('.pass1.progress.txt')), '-']
            cmd += ['-pass', '2', '-passlogfile', passlog]
        cmd += ['-movflags', '+faststart', '-progress', str(output.with_suffix('.progress.txt')), str(staged_output)]
        report['command'] = cmd
        report['commands'] = [first_pass, cmd] if first_pass else [cmd]
        log_path = output.with_suffix('.encoding.log')
        with log_path.open('w', encoding='utf-8') as log:
            if first_pass:
                process = subprocess.run(first_pass, cwd=stage, stdout=log, stderr=log)
                if process.returncode:
                    raise RuntimeError(f'Encoding pass 1 failed; see {log_path}')
            process = subprocess.run(cmd, cwd=stage, stdout=log, stderr=log)
        if process.returncode:
            raise RuntimeError(f'Encoding failed; see {log_path}')
        log_text = log_path.read_text()
        if args.mode == 'burn':
            report['font_selection_log'] = [line for line in log_text.splitlines() if 'fontselect:' in line]
        if args.mode == 'burn' and re.search(r'Glyph .*not found|failed to find.*glyph', log_text, re.I):
            raise RuntimeError(f'Font has missing glyphs; inspect {log_path} before publishing.')
        out_info = probe(staged_output, ffmpeg)
        if abs(float(out_info['format']['duration']) - duration) > .1:
            raise RuntimeError('Output duration differs from input; no delivery published.')
        if stream_hashes(ffmpeg, video, 'a') != stream_hashes(ffmpeg, staged_output, 'a'):
            raise RuntimeError('Copied audio differs from original.')
        report['audio_payload_identical'] = True
        if args.mode == 'soft':
            if stream_hashes(ffmpeg, video, 'v') != stream_hashes(ffmpeg, staged_output, 'v'):
                raise RuntimeError('Copied video differs from original.')
            report['video_payload_identical'] = True
            for i, expected in enumerate(cues):
                decoded = stage / f'track-{i}.srt'
                run([ffmpeg, '-v', 'error', '-i', staged_output, '-map', f'0:s:{i}', '-c:s', 'srt', decoded])
                actual = parse_srt(str(decoded))
                if len(expected) != len(actual) or any(a['text'] != b['text'] or abs(a['start'] - b['start']) > .0011 or abs(a['end'] - b['end']) > .0011 for a, b in zip(expected, actual)):
                    raise RuntimeError(f'Subtitle track {i} failed round-trip verification.')
            report['subtitle_round_trip_verified'] = True
        else:
            run([ffmpeg, '-v', 'error', '-xerror', '-i', staged_output, '-map', '0:v:0', '-map', '0:a?', '-f', 'null', '-'])
            report['full_decode_verified'] = True
            report['visual_review_required'] = 'Inspect beginning, middle, end, and longest multi-line cue for Chinese glyphs and clipping.'
        if {str(p): sha256(p) for p in inputs} != before:
            raise RuntimeError('An input changed during packaging; no delivery published.')
        report['output_duration_sec'] = float(out_info['format']['duration'])
        report['output_sha256'] = sha256(staged_output)
        report['output_bytes'] = staged_output.stat().st_size
        # Exclusive publication on the same filesystem; never replace a prior video.
        os.link(staged_output, output)
        with report_path.open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
    return {'output': str(output), 'report': str(report_path), 'mode': args.mode}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['soft', 'burn'], required=True)
    parser.add_argument('--video', required=True)
    parser.add_argument('--subtitle', action='append', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--timeline', choices=['youtube-source', 'recording-elapsed'], required=True)
    parser.add_argument('--language', action='append', help='ISO 639-2 track code, one per subtitle (soft mode).')
    parser.add_argument('--title', action='append', help='Track title, one per subtitle (soft mode).')
    parser.add_argument('--ffmpeg')
    parser.add_argument('--font', default=DEFAULT_BURN_FONT,
                        help='Font family; macOS defaults to PingFang SC (regular), matching the local VLC Chinese fallback.')
    parser.add_argument('--font-file', help='Optional installed TTF/OTF/TTC/dfont file to load explicitly; macOS PingFang assets are found automatically.')
    parser.add_argument('--font-size', type=int, default=24 if sys.platform == 'darwin' else 18,
                        help='ASS logical size; default 24 for the macOS PingFang preset, 18 elsewhere. Match visible glyph size in previews.')
    parser.add_argument('--burn-style', choices=['soft-gray-box', 'outline'], default='soft-gray-box',
                        help='Burn appearance: translucent gray box (default), or the original outline only. Soft tracks are unaffected.')
    parser.add_argument('--box-opacity', type=float, default=.30, help='Background opacity, 0=transparent to 1=opaque (default: 0.30).')
    parser.add_argument('--box-padding', type=float, default=4, help='Background padding in ASS logical units (default: 4).')
    parser.add_argument('--outline-width', type=float,
                        help='Outline width in ASS units; default 0.8 with gray box, 1.6 for outline only.')
    parser.add_argument('--crf', type=int, default=18)
    parser.add_argument('--video-bitrate-kbps', type=int, help='Target average video bitrate for size-controlled burning; replaces CRF.')
    parser.add_argument('--passes', type=int, choices=[1, 2], default=1,
                        help='Use two passes with --video-bitrate-kbps for a predictable file size (burn mode only).')
    parser.add_argument('--preset', choices=['ultrafast', 'superfast', 'veryfast', 'faster', 'fast', 'medium', 'slow'], default='medium')
    args = parser.parse_args()
    try:
        print(json.dumps(package(args), ensure_ascii=False, indent=2))
    except Exception as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
