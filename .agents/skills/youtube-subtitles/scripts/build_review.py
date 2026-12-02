"""Build an offline, video-linked review page for SRTs on the same time grid."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import quote


TIME = r"(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})"
TIME_ROW = re.compile(rf"^{TIME}\s+-->\s+{TIME}$")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_srt(path):
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    cues, ids = [], set()
    for block in re.split(r"\n[ \t]*\n", text.strip()):
        rows = block.split("\n")
        match = TIME_ROW.fullmatch(rows[1].strip()) if len(rows) >= 3 else None
        if not rows[0].strip().isdigit() or not match:
            raise ValueError(f"Malformed SRT cue {len(cues) + 1}: {path}")
        cue_id = int(rows[0].strip())
        parts = [int(value) for value in match.groups()]
        start, end = [((h * 60 + m) * 60 + s) * 1000 + ms
                      for h, m, s, ms in (parts[:4], parts[4:])]
        content = "\n".join(rows[2:])
        if cue_id in ids or not content.strip() or end <= start:
            raise ValueError(f"Duplicate ID, empty text or invalid duration at cue {len(cues) + 1}: {path}")
        if cues and start < cues[-1]["end_ms"]:
            raise ValueError(f"Overlapping/out-of-order cue {len(cues) + 1}: {path}")
        ids.add(cue_id)
        cues.append({"id": cue_id, "start_ms": start, "end_ms": end, "text": content})
    if not cues:
        raise ValueError(f"Empty SRT: {path}")
    return cues


PAGE = r'''<!doctype html>
<html lang="zh-Hans"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src 'self' file: blob:; connect-src 'none'; base-uri 'none'">
<title>字幕对照审阅</title>
<style>
:root{color-scheme:dark;font:16px system-ui;background:#17191c;color:#eee}
body{margin:0 auto;max-width:1300px;padding:20px}h1{font-size:1.4rem}
.notice{color:#c4cbd4;font-size:.9rem;line-height:1.6}
.viewer{position:relative;--size:3cqw;--bottom:12%;container-type:inline-size}
video{display:block;width:100%;max-height:72vh;background:#000}
#caption{position:absolute;bottom:var(--bottom);left:8%;right:8%;text-align:center;pointer-events:none;font:400 var(--size)/1.35 "PingFang SC","Helvetica Neue",sans-serif;white-space:pre-wrap}
#caption span{display:inline-block;background:#0008;padding:.1em .25em;text-shadow:1px 1px 1px #000,-1px -1px 1px #000}
nav{display:flex;flex-wrap:wrap;gap:14px;align-items:center;padding:14px 0}
select,button,input{font:inherit}button,select{background:#303641;color:inherit;border:1px solid #667080;border-radius:4px;padding:6px}
.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:.95rem}
td,th{border:1px solid #414754;padding:10px;text-align:left;vertical-align:top;min-width:10rem}
td:first-child,th:first-child{min-width:8rem}td{white-space:pre-wrap;line-height:1.55}
tr.active{background:#243f56}tr.flagged{border-left:4px solid #efb849}
small{color:#bdc8d7}#status{color:#efc66f}button{cursor:pointer}
</style></head><body>
<h1 id="title"></h1>
<p class="notice">本地对照审稿：点击时间跳转，切换视频上的字幕语言。这里的字号与位置仅供阅读；烧录效果以编码样片为准。原视频和字幕保持不变。</p>
<div class="viewer"><video controls preload="metadata"></video><div id="caption"><span></span></div></div>
<nav><label>字幕 <select id="language"></select></label>
<label>字号 <input id="size" type="range" min="1.5" max="5.5" step=".1" value="3"></label>
<label>离底部 <input id="bottom" type="range" min="5" max="35" step="1" value="12"></label>
<label>选择本地视频 <input id="file" type="file" accept="video/*,.mov,.mp4,.mkv"></label></nav>
<p id="status" role="status"></p><p id="basis" class="notice"></p>
<div class="scroll"><table><thead><tr id="headers"></tr></thead><tbody></tbody></table></div>
<script id="review-data" type="application/json">__REVIEW_DATA__</script>
<script>
"use strict";
const data=JSON.parse(document.getElementById("review-data").textContent);
const video=document.querySelector("video"), viewer=document.querySelector(".viewer");
const selector=document.getElementById("language"), caption=document.querySelector("#caption span");
const status=document.getElementById("status"), tbody=document.querySelector("tbody");
document.getElementById("title").textContent=data.title;
document.getElementById("basis").textContent="时间依据："+data.timeline+"；媒体 SHA-256："+data.media_sha256;
video.src=data.media_uri;
for(const [index,track] of data.tracks.entries()){
  const option=document.createElement("option"); option.value=index; option.textContent=track.label; selector.append(option);
}
const off=document.createElement("option"); off.value=-1; off.textContent="关闭"; selector.append(off);
for(const label of ["序号 / 时间",...data.tracks.map(t=>t.label),"复核备注"]){
  const th=document.createElement("th"); th.textContent=label; document.getElementById("headers").append(th);
}
function clock(ms){
  const n=Math.floor(ms/1000),h=Math.floor(n/3600),m=Math.floor(n/60)%60,s=n%60;
  return [h,m,s].map(v=>String(v).padStart(2,"0")).join(":")+","+String(ms%1000).padStart(3,"0");
}
for(const [index,cue] of data.tracks[0].cues.entries()){
  const tr=document.createElement("tr"), time=document.createElement("td"), button=document.createElement("button");
  button.textContent=(index+1)+" · "+clock(cue.start_ms)+" → "+clock(cue.end_ms);
  button.addEventListener("click",()=>{video.currentTime=cue.start_ms/1000;update();});
  time.append(button);tr.append(time);
  for(const track of data.tracks){const td=document.createElement("td");td.textContent=track.cues[index].text;tr.append(td);}
  const note=document.createElement("td");note.textContent=data.notes[String(index+1)]||"";tr.append(note);
  if(note.textContent)tr.classList.add("flagged");tbody.append(tr);
}
const rows=Array.from(tbody.children), cues=data.tracks[0].cues;let active=-1;
function update(){
  const ms=Math.round(video.currentTime*1000);let lo=0,hi=cues.length;
  while(lo<hi){const mid=(lo+hi)>>1;if(cues[mid].start_ms<=ms)lo=mid+1;else hi=mid;}
  const next=lo>0&&ms<cues[lo-1].end_ms?lo-1:-1;
  if(next!==active){if(active>=0)rows[active].classList.remove("active");if(next>=0)rows[next].classList.add("active");active=next;}
  const track=Number(selector.value);caption.textContent=active>=0&&track>=0?data.tracks[track].cues[active].text:"";
  caption.hidden=!caption.textContent;
}
video.addEventListener("timeupdate",update);video.addEventListener("seeked",update);selector.addEventListener("change",update);
video.addEventListener("error",()=>{status.textContent="视频暂时无法播放。请选择同一个本地文件；如果浏览器不支持其编码，请用播放器对照 SRT。";});
video.addEventListener("loadedmetadata",()=>{
  status.textContent=cues.at(-1).end_ms>video.duration*1000+50?"注意：字幕超出当前视频时长，请核对是否选择了同一版本。":"";
});
document.getElementById("size").addEventListener("input",e=>viewer.style.setProperty("--size",e.target.value+"cqw"));
document.getElementById("bottom").addEventListener("input",e=>viewer.style.setProperty("--bottom",e.target.value+"%"));
let objectUrl=null;
document.getElementById("file").addEventListener("change",e=>{
  const file=e.target.files[0];if(!file)return;if(objectUrl)URL.revokeObjectURL(objectUrl);
  objectUrl=URL.createObjectURL(file);video.src=objectUrl;
  status.textContent="已选择本地文件。页面不验证替换文件的哈希，请确认与报告中的源文件一致。";
});
update();
</script></body></html>
'''


def build_review(video, subtitles, output, *, labels=None, notes=None, timeline="local-video-elapsed", title=None):
    video, output = Path(video).resolve(), Path(output).resolve()
    subtitles = [Path(path).resolve() for path in subtitles]
    report_path = output.with_suffix(".review.json")
    if not subtitles or not video.is_file() or not all(p.is_file() for p in subtitles):
        raise ValueError("An existing video and at least one existing SRT are required.")
    if output == report_path or output in [video, *subtitles] or report_path in [video, *subtitles]:
        raise ValueError("Output must not replace an input or its review report.")
    if output.exists() or report_path.exists():
        raise FileExistsError("Review output/report already exists; choose a new revision filename.")
    labels = labels if labels is not None else [p.stem for p in subtitles]
    if len(labels) != len(subtitles):
        raise ValueError("Supply one label per subtitle.")
    inputs = [video, *subtitles]
    hashes = {str(path): sha256(path) for path in inputs}
    tracks = [{"label": label, "cues": read_srt(path)} for label, path in zip(labels, subtitles)]
    grid = [(c["start_ms"], c["end_ms"]) for c in tracks[0]["cues"]]
    for track in tracks[1:]:
        if [(c["start_ms"], c["end_ms"]) for c in track["cues"]] != grid:
            raise ValueError("Subtitles must have identical cue counts and millisecond timestamps; reconcile them first.")
    notes = notes if notes is not None else {}
    if not isinstance(notes, dict) or any(not isinstance(k, str) or not k.isdigit() or
            str(int(k)) != k or not 1 <= int(k) <= len(grid) or not isinstance(v, str)
            for k, v in notes.items()):
        raise ValueError("Notes must map 1-based cue numbers (string keys) to text.")
    uri = quote(os.path.relpath(video, output.parent).replace(os.sep, "/"), safe="/")
    data = {"title": title or video.stem, "timeline": timeline, "media_uri": uri,
            "media_sha256": hashes[str(video)], "tracks": tracks, "notes": notes}
    # Escape HTML raw-text terminators and JS separators; render all text with textContent.
    payload = json.dumps(data, ensure_ascii=False).replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = PAGE.replace("__REVIEW_DATA__", payload)
    report = {"schema_version": 1, "kind": "offline-subtitle-review", "timeline": timeline,
              "input_sha256": hashes, "video": str(video), "subtitle_paths": [str(p) for p in subtitles],
              "labels": labels, "cue_count": len(grid), "paired_time_grid_verified": True,
              "review_html_sha256": hashlib.sha256(page.encode()).hexdigest(),
              "media_copied_or_encoded": False, "burn_style_verified": False,
              "acoustic_alignment_verified": False, "notes": notes}
    if hashes != {str(path): sha256(path) for path in inputs}:
        raise RuntimeError("An input changed while building the review.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        handle.write(page)
    try:
        with report_path.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except Exception:
        output.unlink()
        raise
    return {"output": str(output), "report": str(report_path), "cue_count": len(grid)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True)
    parser.add_argument("--subtitle", action="append", required=True)
    parser.add_argument("--label", action="append")
    parser.add_argument("--output", required=True)
    parser.add_argument("--notes", help="JSON object mapping 1-based cue numbers to review notes.")
    parser.add_argument("--timeline", default="local-video-elapsed", help="Documented timing basis; a label is not proof of alignment.")
    parser.add_argument("--title")
    args = parser.parse_args()
    try:
        notes = json.loads(Path(args.notes).read_text(encoding="utf-8")) if args.notes else None
        print(json.dumps(build_review(args.video, args.subtitle, args.output, labels=args.label,
                                      notes=notes, timeline=args.timeline, title=args.title), ensure_ascii=False, indent=2))
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
