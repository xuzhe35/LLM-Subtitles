# Subtitle workflow preferences

The user changed the default timing target on 2026-09-07. For subtitle projects
with a user-supplied local video, align the English OCR subtitles to that exact
local video's elapsed time. Prefer its visible subtitle transitions as timing
evidence. This preference supersedes older skill defaults that target YouTube.

- Reuse reviewed OCR text and preserved local frame timing where available.
- Do not apply a recording-to-YouTube offset to the local delivery SRT.
- Keep the target video path and checksum in the quality/alignment report.
- If the local video has been cut or changed, verify timing against that new
  file before reusing timestamps. Do not assume a constant offset across edits.
- Treat YouTube as a source/reference unless the user explicitly requests its
  timeline. When no local video exists, use the supplied media and state the
  actual timing basis.
- Keep original evidence and earlier timeline versions; create a clearly named
  local SRT and identify it as the current preferred delivery.
- When translating the local SRT, preserve its timestamps unless the user asks
  for a timing change.

## Optional video delivery

- New subtitle projects default to SRT delivery and review. Burn subtitles into
  an MP4 only after the user explicitly selects the content and requests it.
- The user decides which content is suitable for social-media publication.
  Keep the review subtitles faithful to the full source; do not preemptively
  omit or soften content based on an assumed publication restriction.

## Default Chinese-English burn appearance

The user approved the Jensen Huang bilingual burn on 2026-11-12 and explicitly
made its appearance the default for future Chinese-English burned subtitles.
This supersedes older burn-style defaults for bilingual delivery only.

- Use `styles/bilingual-burn.default.json` as the durable style preset and
  `tools/burn_bilingual_video.py` to apply it through the existing packaging helper.
- Put Simplified Chinese above English, bottom-centred; preserve reviewed line
  breaks. Authoring targets are up to two Chinese lines and three English lines,
  wrapping around 32 Chinese / 70 English characters when preparing subtitles.
- Chinese: PingFang SC regular, ASS size 12. English: Helvetica Neue regular,
  ASS size 10.5. These are logical ASS sizes, not pixel sizes; scale naturally
  with the video resolution. Do not substitute the older size-24 bilingual style.
- White regular text, fine black outline of 0.5 ASS units; no faux bold.
- One continuous dark background rectangle for the entire bilingual cue:
  black `#000000`, 50% opacity (50% transparency), padding 2 ASS units,
  libass BorderStyle 4. Do not create separate overlapping line boxes.
- ASS margins: bottom 14, left/right 24; retain the selected source timeline.
- Reference delivery:
  `Subtitle Projects/The Rise and Reckoning of Jensen Huang/final/The Rise and Reckoning of Jensen Huang.bilingual.burned.mp4`.
- Reuse this style without asking the user to choose it again. Burn an MP4 only
  when requested; a style preference alone does not request an encode. Keep
  original video and reviewed SRT files unchanged, and verify a short preview
  before a new full delivery.

## Preferred Chinese terminology

- Translate the Thai honorific `Luangta` as “隆塔”, not “隆达”. This is the user’s preferred rendering and applies consistently to future subtitle projects.
- For Luangta-related Dhamma subtitles, describe the cessation of defilements,
  clinging and causes of suffering with intransitive or state expressions. Avoid
  using “断” or “灭” transitively to suggest an agent actively destroys them.
  Prefer “烦恼止息”, “执取已尽”, “愿心中的苦因止息” and “心中的执著，彻底止息”.
  Natural intransitive descriptions such as “生灭” or “灭去” remain acceptable.
