import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.package_subtitle_video import burn_style, find_ffmpeg, package, run, sha256, validate_srt


class VideoPackagingTests(unittest.TestCase):
    def test_rejects_invalid_background_values(self):
        args = argparse.Namespace(font='Heiti SC', font_size=18, burn_style='soft-gray-box',
                                  box_opacity=float('nan'), box_padding=4)
        with self.assertRaises(ValueError):
            burn_style(args)
        args.box_opacity = .3
        args.box_padding = -1
        with self.assertRaises(ValueError):
            burn_style(args)
        args.box_padding = 4
        args.outline_width = float('inf')
        with self.assertRaises(ValueError):
            burn_style(args)

    def test_rejects_overlap_and_wrong_timeline_bounds(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'subtitles.srt'
            path.write_text('1\n00:00:00,000 --> 00:00:01,000\n第一句\n\n2\n00:00:00,900 --> 00:00:01,500\n第二句\n')
            with self.assertRaisesRegex(ValueError, 'Overlapping'):
                validate_srt(path, 2)
            path.write_text('1\n00:00:00,000 --> 00:00:03,000\n时间轴不匹配\n')
            with self.assertRaisesRegex(ValueError, 'exceeds media'):
                validate_srt(path, 2)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg is not installed')
    def test_soft_tracks_round_trip_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="字幕 'colon: [test] ") as temp:
            root = Path(temp)
            video = root / '原片.mp4'
            ffmpeg = find_ffmpeg('soft')
            # No-audio media is valid and must remain supported.
            run([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', 'color=size=320x180:rate=10:duration=1', '-c:v', 'libx264', video])
            zh = root / "字幕'中文.srt"
            bi = root / '双语.srt'
            zh.write_text('1\n00:00:00,100 --> 00:00:00,800\n正念与不执著\n')
            bi.write_text('1\n00:00:00,100 --> 00:00:00,800\n正念与不执著\nMindfulness without attachment\n')
            before = [sha256(path) for path in [video, zh, bi]]
            args = argparse.Namespace(video=str(video), subtitle=[str(zh), str(bi)], output=str(root / 'soft.mp4'),
                                      timeline='recording-elapsed', mode='soft', language=['zho', 'zho'],
                                      title=['中文', '双语'], font='Arial', font_size=18, crf=18, preset='fast', ffmpeg=ffmpeg)
            result = package(args)
            report = json.loads(Path(result['report']).read_text())
            self.assertTrue(report['subtitle_round_trip_verified'])
            self.assertTrue(report['video_payload_identical'])
            self.assertEqual(before, [sha256(path) for path in [video, zh, bi]])
            with self.assertRaises(FileExistsError):
                package(args)

    @unittest.skipUnless(Path('/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg').exists(), 'libass build unavailable')
    def test_burn_handles_filter_punctuation_in_input_paths(self):
        with tempfile.TemporaryDirectory(prefix="中文 'colon: [test] ") as temp:
            root = Path(temp)
            ffmpeg = find_ffmpeg('burn')
            video = root / '源.mp4'
            run([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', 'color=size=640x360:rate=10:duration=1',
                 '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1', '-c:v', 'libx264', '-c:a', 'aac', video])
            subtitle = root / "字幕'中文.srt"
            subtitle.write_text('1\n00:00:00,100 --> 00:00:00,800\n心清楚地看见自己\n正念\n')
            args = argparse.Namespace(video=str(video), subtitle=[str(subtitle)], output=str(root / 'burned.mp4'),
                                      timeline='recording-elapsed', mode='burn', language=None, title=None,
                                      font='PingFang SC', font_size=18, crf=18, preset='ultrafast', ffmpeg=ffmpeg)
            report = json.loads(Path(package(args)['report']).read_text())
            self.assertTrue(report['audio_payload_identical'])
            self.assertTrue(report['full_decode_verified'])
            self.assertEqual(report['render_style_preset'], 'soft-gray-box')
            self.assertTrue(any('PingFangSC-Regular' in line for line in report['font_selection_log']))
            self.assertIn(report['font']['source_file'], report['input_sha256'])
            # A real rendered frame must differ from the unrendered source.
            def frame_hash(path, time='0.4'):
                return run([ffmpeg, '-v', 'error', '-ss', time, '-i', path, '-map', '0:v:0', '-frames:v', '1', '-f', 'hash', '-'])
            self.assertEqual(frame_hash(video, '0.0'), frame_hash(root / 'burned.mp4', '0.0'))
            self.assertNotEqual(frame_hash(video), frame_hash(root / 'burned.mp4'))
            # On black video, the #303030/30% box is about RGB 14, while white
            # text is much brighter. Detect its actual decoded rectangle, then
            # sample the side padding from top to bottom: two unequal lines must
            # share one box, with no doubled opacity or a short second-line box.
            pixels = subprocess.check_output([ffmpeg, '-v', 'error', '-ss', '0.4', '-i', root / 'burned.mp4',
                                               '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
            def gray(x, y):
                at = (y * 640 + x) * 3
                return sum(pixels[at:at + 3]) / 3
            points = [(x, y) for y in range(360) for x in range(640) if 10 <= gray(x, y) <= 20]
            self.assertTrue(points, 'Translucent background was not rendered.')
            left, right = min(x for x, y in points), max(x for x, y in points)
            top, bottom = min(y for x, y in points), max(y for x, y in points)
            self.assertGreater(left, 0)
            self.assertLess(right, 639)
            self.assertTrue(all(9 <= gray(left + 4, y) <= 22 for y in range(top + 4, bottom - 3)),
                            'Multi-line background is not one uniformly translucent box.')
            # The explicit legacy appearance really removes the background.
            args.burn_style = 'outline'
            args.video_bitrate_kbps = 300
            args.passes = 2
            args.output = str(root / 'outline.mp4')
            outline = json.loads(Path(package(args)['report']).read_text())
            self.assertIsNone(outline['background_box'])
            self.assertEqual(outline['encoder']['passes'], 2)
            self.assertEqual(len(outline['commands']), 2)
            self.assertTrue(outline['audio_payload_identical'])
            self.assertTrue(outline['full_decode_verified'])
            plain = subprocess.check_output([ffmpeg, '-v', 'error', '-ss', '0.4', '-i', root / 'outline.mp4',
                                             '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
            at = (((top + bottom) // 2) * 640 + left + 4) * 3
            self.assertLess(sum(plain[at:at + 3]) / 3, 4)


if __name__ == '__main__':
    unittest.main()
