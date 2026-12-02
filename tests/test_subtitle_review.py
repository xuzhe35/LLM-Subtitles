import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import unquote


SCRIPT = Path(__file__).resolve().parents[1] / '.agents/skills/youtube-subtitles/scripts/build_review.py'
spec = importlib.util.spec_from_file_location('subtitle_review', SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class SubtitleReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="字幕 'colon: ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.video = self.root / "源 ' #?.mp4"
        self.video.write_bytes(b'untouched media fixture')
        self.en, self.zh = self.root / 'en.srt', self.root / 'zh.srt'
        self.en.write_text('1\n00:00:00,125 --> 00:00:00,900\nFirst line\nSecond line\n\n2\n00:00:01,001 --> 00:00:02,002\nTheir stilling is supreme happiness.\n')
        self.zh.write_text('1\n00:00:00,125 --> 00:00:00,900\n诸行无常\n\n2\n00:00:01,001 --> 00:00:02,002\n诸行的止息，为无上的安乐。\n')
        self.output = self.root / 'review' / 'index.html'

    def build(self, **kwargs):
        return review.build_review(self.video, [self.en, self.zh], self.output,
                                   labels=['English', '简体中文'], **kwargs)

    def payload(self):
        page = self.output.read_text()
        match = re.search(r'<script id="review-data" type="application/json">(.*?)</script>', page, re.S)
        return page, json.loads(match[1])

    def test_pairing_exact_times_line_breaks_paths_and_immutable_inputs(self):
        inputs = [self.video, self.en, self.zh]
        before = [p.read_bytes() for p in inputs]
        result = self.build(notes={'2': 'Approved ending'})
        page, data = self.payload()
        self.assertEqual(data['tracks'][0]['cues'][0]['text'], 'First line\nSecond line')
        self.assertEqual(data['tracks'][0]['cues'][1]['end_ms'], 2002)
        self.assertEqual((self.output.parent / unquote(data['media_uri'])).resolve(), self.video)
        self.assertEqual([p.read_bytes() for p in inputs], before)
        report = json.loads(Path(result['report']).read_text())
        self.assertEqual(report['input_sha256'][str(self.zh)], hashlib.sha256(before[2]).hexdigest())
        self.assertFalse(report['media_copied_or_encoded'])
        self.assertFalse(report['acoustic_alignment_verified'])
        self.assertFalse(report['burn_style_verified'])
        self.assertEqual(report['cue_count'], 2)
        self.assertEqual(sorted(p.name for p in self.output.parent.iterdir()), ['index.html', 'index.review.json'])
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(page, self.output.read_text())

    def test_rejects_a_one_millisecond_mismatch_before_writing(self):
        self.zh.write_text(self.zh.read_text().replace('00:00:01,001', '00:00:01,002'))
        with self.assertRaisesRegex(ValueError, 'identical'):
            self.build()
        self.assertFalse(self.output.exists())

    def test_rejects_missing_cue_and_overlapping_cue(self):
        original = self.zh.read_text()
        self.zh.write_text(original.split('\n\n')[0] + '\n')
        with self.assertRaisesRegex(ValueError, 'identical'):
            self.build()
        self.zh.write_text(original.replace('00:00:01,001', '00:00:00,899'))
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            self.build()

    def test_source_text_cannot_escape_json_script(self):
        attack = '</script><img src=x onerror=alert(1)>&\u2028'
        self.zh.write_text(self.zh.read_text().replace('诸行无常', attack))
        self.build(notes={'1': attack}, title=attack)
        page, data = self.payload()
        self.assertNotIn('</script><img', page)
        self.assertEqual(data['title'], attack)
        self.assertEqual(data['notes']['1'], attack)
        self.assertEqual(data['tracks'][1]['cues'][0]['text'], attack)
        self.assertIn("connect-src 'none'", page)

    def test_rejects_invalid_notes_or_label_count(self):
        for notes in ({'0': 'bad'}, {'3': 'bad'}, {'01': 'bad'}, {'1': []}, []):
            with self.subTest(notes=notes), self.assertRaises(ValueError):
                self.build(notes=notes)
        with self.assertRaises(ValueError):
            review.build_review(self.video, [self.en, self.zh], self.output, labels=['one'])
        self.assertFalse(self.output.exists())

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_generated_javascript_syntax_and_cue_switching(self):
        self.build()
        page, data = self.payload()
        script = re.findall(r'<script>(.*?)</script>', page, re.S)[0]
        script_path = self.root / 'review.js'
        script_path.write_text(script)
        subprocess.run(['node', '--check', script_path], check=True, capture_output=True)
        # Minimal DOM harness exercises actual generated event handlers and cue boundaries.
        harness = r'''
const assert=require('node:assert/strict');
class Element {
  constructor(){this.children=[];this.value='0';this.textContent='';this.hidden=false;this.listeners={};this.classList={add(){},remove(){}};this.style={setProperty(){}};}
  append(x){this.children.push(x);}addEventListener(name,fn){this.listeners[name]=fn;}
}
const selectors={};for(const key of ['video','.viewer','#caption span','tbody'])selectors[key]=new Element();
const ids={};for(const key of ['review-data','language','status','title','basis','headers','size','bottom','file'])ids[key]=new Element();
ids['review-data'].textContent=JSON.stringify(DATA);
selectors.video.currentTime=0;
const document={querySelector(key){return selectors[key];},getElementById(key){return ids[key];},createElement(){return new Element();}};
'''.replace('DATA', json.dumps(data, ensure_ascii=False))
        checks = r'''
assert.equal(tbody.children.length,2);assert.equal(caption.hidden,true);
video.currentTime=.125;video.listeners.timeupdate();assert.equal(caption.textContent,'First line\nSecond line');
selector.value='1';selector.listeners.change();assert.equal(caption.textContent,'诸行无常');
video.currentTime=.9;video.listeners.timeupdate();assert.equal(caption.hidden,true);
video.currentTime=1.001;video.listeners.seeked();assert.equal(caption.textContent,'诸行的止息，为无上的安乐。');
selector.value='-1';selector.listeners.change();assert.equal(caption.hidden,true);
'''
        runtime = self.root / 'runtime.js'
        runtime.write_text(harness + '\n' + script + '\n' + checks)
        result = subprocess.run(['node', runtime], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
