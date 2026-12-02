# Optional MP4 subtitle delivery

Use this only when the user requests a video containing already-reviewed subtitles.
Ordinary subtitle work still ends with translated/bilingual SRT files. Reuse the
current reviewed SRT and matching video; do not restart acquisition, OCR, ASR or
translation for packaging alone. Burning subtitles is rendering, not OCR.

## Choose delivery and preserve the timing basis

- **Soft / embedded:** switchable MP4 `mov_text` tracks. Video and audio are
  copied without re-encoding; player support controls display and styling.
  Multiple language/bilingual SRTs can be separate tracks, first track default.
- **Burn / hard:** one SRT, permanently rendered into the picture. Re-encodes
  video, copies audio. Use a bilingual SRT only if the user wants both languages
  on screen. Explain that a hard-subtitle output cannot switch subtitles off.
- Resolve ambiguous requests from context; otherwise clarify soft versus hard
  before a long encode. Do not automatically produce both full-size videos.
- Select the exact target media and record its checksum. Follow the user's
  requested timeline, otherwise repository `AGENTS.md`. A YouTube-timed SRT must
  match the source video's elapsed time; a screen recording requires an already
  verified mapping. The helper's timeline label records the decision, not proof
  of synchronization. Never apply an offset or retime SRTs merely to make them fit.
- Keep original media, SRTs and previous deliveries. Use a new output filename;
  names should identify soft/burned and the subtitle language when useful.

## Dependencies

Use an existing FFmpeg/ffprobe. For burn mode, verify `ffmpeg -filters` lists
`subtitles` (libass); installing libass alone does not add the filter to an
already-built FFmpeg. On this Mac, `ffmpeg-full` supplies the filter and is kept
alongside the regular FFmpeg. The helper discovers common Homebrew locations,
or accepts `--ffmpeg /absolute/path/to/ffmpeg`.

If missing, explain the local installation and install when authorized. An
explicit request to install the missing components already grants that scope.
For macOS/Homebrew, `brew install ffmpeg-full` is a known option; it can pull
additional dependencies. Avoid replacing the default FFmpeg or changing shell
startup configuration just for this feature. No API keys or AI models are needed.

Check a suitable Chinese font on the current system rather than assuming Arial
covers it. On this Mac, prefer **`PingFang SC` regular (苹方简体常规体)**, the user's
VLC-like appearance preference. The local VLC 3.0.23 configuration lists
`Helvetica Neue`, but the Chinese characters in the reference phrase resolve to
`PingFangSC-Regular` through CoreText's `CTFontCreateForString`, as used by
[VLC's macOS fallback code](https://github.com/videolan/vlc-3.0/blob/master/modules/text_renderer/freetype/fonts/darwin.c).
Do not set only Helvetica Neue and assume its Chinese fallback will be identical
on other renderers or machines. Use the verified Chinese face explicitly, with
normal weight and natural character proportions; avoid faux bold or stretching.
This identifies the local fallback, not an exact pixel-level identification of
any screenshot. Other machines need a verified installed CJK font; Heiti SC may
be used as a fallback, but is not the preferred appearance. Correct missing
fonts/glyphs before delivery and inspect FFmpeg's font-selection log.

On recent macOS versions, CoreText may return `Reserved/PingFangUI.ttc`, which
the local FreeType/libass build cannot open. The helper automatically loads an
installed public `PingFang.ttc` from the system font assets into its temporary
fonts directory. It does not install, modify or redistribute system fonts.
`--font-file /absolute/path/to/PingFang.ttc` can supply an installed font explicitly.
Confirm the encoding log selects `PingFangSC-Regular`; the packaging report
records the font file, hash and actual selection log. A font-family label alone
is insufficient validation, and missing glyphs must not be accepted as success.

## Reusable local helper

Run from the repository root with `.venv/bin/python` (or `python3`). The helper is
`tools/package_subtitle_video.py`. Inputs are UTF-8 SRT files. It rejects empty,
overlapping, out-of-order, invalid-duration and media-out-of-bounds cues. It does
not change wording, segmentation, timestamps or playback speed.

```bash
.venv/bin/python tools/package_subtitle_video.py \
  --mode soft --video 'VIDEO.mp4' \
  --subtitle 'VIDEO.zh-Hans.srt' --language zho --title '简体中文' \
  --subtitle 'VIDEO.zh-Hans-en.srt' --language zho --title '中英双语' \
  --timeline youtube-source --output 'VIDEO.soft-subtitles.mp4'
```

```bash
.venv/bin/python tools/package_subtitle_video.py \
  --mode burn --video 'VIDEO.mp4' --subtitle 'VIDEO.zh-Hans.srt' \
  --timeline youtube-source --font 'PingFang SC' --font-size 24 \
  --burn-style soft-gray-box \
  --crf 18 --preset fast --output 'VIDEO.zh-Hans.burned.mp4'
```

Use `--timeline recording-elapsed` for a verified local-media timeline. Do not
change it to `youtube-source` merely because the project also has a URL.

For a requested file-size budget, use `--video-bitrate-kbps K --passes 2`
instead of CRF, with `--preset medium` or `slow` after checking representative
excerpts. Estimate the video bitrate from the target bytes and duration, subtract
the copied audio bitrate and allow a little container overhead. Reuse the
original resolution and frame rate unless the user requests a change. Two-pass
mode renders the same SRT/style in both passes and adds a `.pass1.progress.txt`
file; the standard progress file tracks the second pass. Check actual final size
and picture/subtitle clarity rather than treating the bitrate estimate as a
quality guarantee.

## Choose the current scoped style

Style precedence is: the user's current request, applicable `AGENTS.md`, latest
approved preset for that delivery type, then the helper's legacy fallback.
Always preserve approved text/times and authored line breaks. ASS sizes and
margins are logical units, not output pixels; preview at the actual resolution.

| Delivery type | Preset and scope |
| --- | --- |
| Chinese-English together | `styles/bilingual-burn.default.json` via `tools/burn_bilingual_video.py`; Chinese above English, continuous black 50% box; see repository `AGENTS.md` |
| Panjia songs, separate English/Chinese projection videos | `styles/panjia-separate-burn.compact.json`; scoped compact/lower revision, one phrase and at most two lines per screen |
| No approved preset applies | The generic helper's legacy `soft-gray-box` fallback: PingFang SC 24 on macOS, gray `#303030`/30% opacity, padding 4, outline 0.8; inspect a preview before adopting it |

The Panjia separate-language preset retains Chinese PingFang SC regular size 33,
English Helvetica Neue regular size 28, bottom margin 36, side margins 42,
outline 0.6, white text, black 50% opacity, padding 1.5. The latest revision made
the large projection lettering smaller and slightly lower to reduce picture
obstruction. These values are not the global bilingual default or a universal
projection guarantee. Maintain generous safe areas; a real sala may still need
onsite feedback. Do not carry an earlier larger setting forward just because it
was once approved.

For the global bilingual preset, use the dedicated wrapper, not the generic
helper's size-24 fallback:

```bash
.venv/bin/python tools/burn_bilingual_video.py \
  --video 'VIDEO.mp4' --bilingual 'VIDEO.zh-Hans-en.srt' \
  --chinese 'VIDEO.zh-Hans.srt' \
  --timeline recording-elapsed --output 'VIDEO.bilingual.burned.mp4'
```

Read each helper's `--help` before invoking it. The generic packaging CLI does
**not** currently accept a style JSON, arbitrary margins or box RGB. The scoped
Panjia JSON includes complete libass `force_style` strings for a project renderer
or an explicit ASS render; merely passing its font size to the generic CLI does
not reproduce it. Do not invent unsupported flags. Keep any adapted renderer
in project `work/`, persist the exact effective style in its report, and keep
safe staged font/subtitle paths as in the packaging helper. Avoid global
`subprocess.run` monkeypatches to inject options.

For box/outline adjustments supported by the generic helper, `--box-opacity`
uses 0=transparent and 1=opaque; 50% transparency equals opacity 0.5. ASS alpha
runs the opposite direction: `&H80` is approximately half transparent. Use
`--box-padding` (0–20) and `--outline-width` (0–10) as supported. The `outline`
style removes the box. Regular weight and verified font metrics matter as much
as the numerical font size; avoid faux bold or stretching.

Implementation: libass `BorderStyle=4`, `BackColour` for the box, and `Shadow` for
padding keep the outline and one background rectangle independent. See the
[libass extension documentation](https://github.com/libass/libass/wiki/Libass%27-ASS-Extensions#borderstyle4).
Do not substitute `BorderStyle=3`, which makes separate line boxes and uses the
outline colour for them. These settings apply only to locally rendered hard
subtitles; MP4 `mov_text` soft tracks still depend on the player's styling.
A style-only request needs a representative preview; encode a full delivery
when requested. Keep the approved SRT hash unchanged.

## Preserve nonzero media starts and video frames

Probe video and audio streams separately before encoding: `start_pts`,
`start_time`, `time_base`, frame rate, dimensions, frame count and duration.
Container duration alone can hide a shifted first video frame or a changed
video/audio relationship. For example, a 30 fps video can begin at 0.033 seconds
while audio begins at zero; normalizing that video to zero can duplicate a frame
or shift subtitle timing despite identical copied audio bytes.

The generic helper verifies durations/audio payloads but does **not** currently
configure passthrough timestamps or verify frame/start preservation. For a
nonzero-start input or a source requiring exact frame preservation, adapt the
project renderer explicitly and test a short excerpt before a full encode.
A verified MP4/libx264 pattern was:

```text
ffmpeg -copyts -i SOURCE ... -vf subtitles=... -c:v libx264 ...
       -fps_mode:v passthrough -enc_time_base:v NUM:DEN
       -video_track_timescale DEN -c:a copy OUTPUT.mp4
```

Here `NUM:DEN` must come from the source video's actual time base; do not copy
`1:90000` from an earlier project blindly. Track-timescale choice is MP4-specific
and requires output verification for the actual source, especially VFR or other
containers. Do not add `-start_at_zero`, `-r`, a trim, speed filter, or a timestamp
shift without a justified timeline change. If a source cannot be represented
exactly in the requested output, report the measured difference instead of
claiming preservation. Absolute/negative presentation starts require an explicit
mapping to the SRT clock; `-copyts` alone is not that mapping.

Compare source/output frame counts (decode/count when metadata is absent), frame
rates/time bases and stream starts, allowing only the relevant time-base
quantization. Check the actual first frame and cue transitions. Hash-identical
copied audio establishes payload identity, **not** audio clock identity. Preserve
all approved SRT timestamps and bytes during a packaging-only request.

## Verify before delivery

For a new font/layout, first render a short representative excerpt with a matching
subset of cues. Crop media and preview SRT together; never reuse clip-relative
times in the full delivery. Inspect Chinese glyphs, longest/multi-line cues,
contrast, margins, clipping and obstruction of important picture content.

The helper writes an encoding log, progress text and `.packaging.json` beside the
new video. It hashes inputs, refuses overwrite, checks output duration and audio
payload identity, and publishes a video only after those checks pass. Soft mode
also verifies video payload identity and round-trips every subtitle track back
to SRT, comparing text and timestamps (within 1 ms). Burn mode decodes the whole
output to detect corruption. It stages safe subtitle filenames so Chinese paths,
spaces, apostrophes and filter punctuation in original filenames are not treated
as filter expressions or shell commands.

For burn mode, also visually inspect beginning/middle/end and the longest cue on
the actual encoded output. Confirm subtitle transitions follow the selected SRT
and that no scene cut, trim, speed change or start-time shift was introduced.
For a constrained projection layout, render every cue once on a synthetic plain
background with the exact libass/font settings to detect auto-wrap, clipping and
safe-area violations. Measure glyph bounds/line bands rather than just the dark
box. This is rendering analysis, not OCR, and cannot replace actual-output review.
Inspect unusually long cues, short CJK cues and user-edited lines on the encoded
video. For automated pixel checks, compare a focused subtitle region around cue
on/off boundaries; whole-frame averages can miss four Chinese characters. Use a
reasonable codec-noise tolerance rather than expecting source/output pixels to
be identical after a lossy encode.

Check audio/video stream starts and frame preservation as described above; a
duration match alone is not proof of synchronization. Record actual visual checks in the
packaging/quality report; automated decode alone does not verify subtitle pixels.

Return the MP4 link, soft versus burned mode, selected track/language, timeline,
and validation outcome. Append packaging details to the project's quality report,
including input/output hashes, encoder/style and material limitations. Keep SRTs
as editable deliverables even when a video is requested.


Stage encodes/logs/check frames under project `work/`, then publish only the
verified current deliverables to `final/` when that layout is requested. The
helper's adjacent `.packaging.json` and logs can remain in `work/` if a final
copy is published with matching hash. Clean generated previews/pass files only
after successful verification and within the authorized deletion scope; preserve
evidence, approved SRTs and original media. Distinguish automated checks, visual
inspection, actual listening and real projection feedback in the report.
