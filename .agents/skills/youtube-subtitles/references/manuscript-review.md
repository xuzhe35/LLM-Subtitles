# Manuscript translation and video-linked review

Use for local media plus an author manuscript/lyrics, separate language
deliveries, side-by-side review, or corrections to an approved translation.

## Establish what was actually performed

- A matching MP4/MOV and DOCX can be sufficient; a missing YouTube URL is not a
  blocker. Record the exact media and document versions/hashes.
- Extract DOCX paragraphs/tables while retaining stable paragraph references.
  Distinguish a verbatim spoken-language transcript from an author's translation
  or an earlier script. Filename/language alone does not establish that role.
- Identify the sung/spoken languages from voiced excerpts. Singing may mix Thai
  and Pali while the document contains only English. Align reviewed text in the
  audible language; map its phrase IDs to the author wording and translations.
  Preserve machine-generated Thai/Pali alignment aids as machine evidence.
- First reconcile document structure against the complete recording: performed
  stanzas, repetitions, instrumental gaps, omissions and reordered lines. A long
  manuscript may contain whole sections absent from the final edit. Keep them
  in an unused-material ledger; never squeeze them into silent gaps.
- If audio contradicts the manuscript, keep both readings with evidence and
  explain the repair. Do not silently call corrected English an exact author
  quotation. Conversely, ASR uncertainty alone does not justify changing a
  credible author text. Resolve disagreements with focused audio evidence.

For singing, bounded phrase groups plus neighboring context often align better
than an entire song. Refine suspicious phrases separately. Inspect initial words
stretched across music, collapsed tokens and repeated refrains. Intro/outro ASR
hallucinations are common; confirm non-speech before dropping any cue. Reuse an
appropriate cached multilingual model; use an independent local ASR pass only
where disagreements or missing content justify it. See
[audio-alignment.md](audio-alignment.md) for alignment mechanics.

Keep a phrase ledger containing source IDs, time basis, manuscript paragraph,
audible source or alignment aid, delivery wording, evidence, and unresolved
issues. Share one reviewed time grid across English/Chinese deliveries when
their phrase boundaries correspond. Translation JSON still has no timestamps.

## Meaning and terminology review

Compare complete clauses, including negation, agency, tense, scope and repeated
terms, rather than matching isolated words. For a translated author manuscript,
compare target wording against both the manuscript and audible meaning.

For Buddhist material, use established Chinese expressions when they preserve
the actual meaning: e.g. 诸行无常, 诸行皆苦, 诸法无我, 如实知见, 寂灭为乐.
Keep 行/法 and 无常/苦/无我 distinct; do not insert 涅槃 or scriptural quotations
merely to sound canonical. Confirm unfamiliar Pali terms against available
authoritative evidence; retain uncertainty instead of guessing from spelling.

Follow project terminology and user corrections. In Luangta-related material,
use 隆塔 and prefer state/intransitive expressions such as 执取已尽,
愿心中的苦因止息, 心中的执著，彻底止息. Avoid suggesting an agent actively
destroys defilements with transitive 断/灭. This does not prohibit natural 生灭,
灭去, or the established noun 寂灭. These preferences are scoped to the relevant
material, not a global ban on Chinese characters.

When a sentence spans two cues, make the relation readable across the boundary;
for example, the approved ending “诸行的止息，” / “为无上的安乐。” retains one
sentence across a musical pause. Do not merge cues across that pause solely to
make a grammatical sentence fit one display.

## Author separate-language screens

When requested, prepare English-only and Chinese-only SRTs and videos separately.
Do not substitute an on-screen bilingual stack. Aim for one phrase/sentence at a
time and at most two rendered lines for the Panjia projection deliveries.
Preserve musical phrase timing when a complete sentence spans several cues.

Wrap at semantic boundaries using actual font measurements where practical.
Character counts are starting points: English word lengths and CJK metrics
differ, and libass can auto-wrap again. Check the rendered result at delivery
resolution. If wording or segmentation needs changing, do that during subtitle
review; a style-only revision must not silently re-author approved content.

## Offline side-by-side review without an encode

Use the bundled helper (standard-library Python only):

```bash
.venv/bin/python .agents/skills/youtube-subtitles/scripts/build_review.py \
  --video 'PROJECT/VIDEO.mp4' \
  --subtitle 'PROJECT/review/VIDEO.en.srt' --label English \
  --subtitle 'PROJECT/review/VIDEO.zh-Hans.srt' --label 简体中文 \
  --notes 'PROJECT/work/review-notes.json' \
  --output 'PROJECT/review/index.html'
```

`--notes` is optional: a JSON object mapping 1-based cue numbers to review notes,
e.g. `{"64":"Ending revised by user"}`. Every supplied SRT must share the exact
same cue count and millisecond time grid; the helper rejects mismatches rather
than inventing pairings. For unpaired evidence, reconcile by explicit phrase IDs
first or present a separately labeled evidence table.

The page references the original local video by relative URI, copies no media,
and uses no network resources. It provides language switching, original authored
line breaks, parallel text, clickable seek times and flagged rows. A local-file
picker is available if browser file access or the codec prevents playback;
MOV playback depends on the browser. No re-encode is implied. Browser overlay
metrics approximate a review display; use a libass-encoded excerpt to approve
burn appearance. The adjacent JSON report locks media/SRT hashes and timing
basis. Never present HTML review as evidence of a completed burn or acoustic QA.

## Apply small corrections without collateral changes

1. Snapshot current approved files/hashes into `work/revisions/` or an equivalent
   revision record. Determine whether the request changes wording, timing or
   style. Preserve all unaffected dimensions.
2. For wording edits, update the authoritative target windows/context and regenerate
   delivery/review artifacts. Check cue IDs/count, all time rows, unaffected text
   and other-language file hashes. Do not modify English for a Chinese-only edit.
3. Keep user-approved phrase overrides durable in the authoring data; otherwise
   rerunning a layout/export helper can restore an older translation.
4. Refresh review pages, terminology and quality reports together. Confirm the
   exported SRT round-trips with intended line breaks and exact integer-ms times.
5. For timing-only changes, follow the text-lock procedure in audio alignment.
   For style-only changes, reuse identical approved SRT bytes and render a new
   named video. Do not repeat ASR/translation for either operation.

## Delivery and disk use

Keep jobs, raw alignments, evidence, revision records, reports and temporary
preview encodes under `work/` or a review directory. Keep `final/` limited to
current deliverables when requested. After verified delivery, remove only known
generated previews/pass files within the authorized scope. Retain original
media/manuscripts and essential provenance. Delete previous deliveries only
when authorized; moving them elsewhere does not reclaim disk space.

Report separately: structural/automated checks, visual inspection, local ASR
cross-checks, actual listening, and any real projection review. A valid SRT is not
proof of semantic accuracy, and a screenshot cannot establish sala visibility.
