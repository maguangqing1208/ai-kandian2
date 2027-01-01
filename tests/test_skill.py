import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import brief
import episode
import review
import render


class TestWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.ex = ROOT / "examples" / "inbox.json"
        self.d = json.loads(self.ex.read_text(encoding="utf-8"))

    def test_docx_rels_and_collision(self):
        f = self.p / "新闻.docx"
        with ZipFile(f, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="w" xmlns:r="r" xmlns:a="a">'
                       '<w:p><w:t>消息一</w:t><a:blip r:embed="im"/></w:p>'
                       '<w:tbl><w:p><w:hyperlink r:id="url"><w:t>原文</w:t></w:hyperlink>'
                       '</w:p></w:tbl></w:document>')
            z.writestr("word/_rels/document.xml.rels",
                       '<Relationships><Relationship Id="im" Target="media/p.png"/>'
                       '<Relationship Id="url" TargetMode="External" Target="https://example.org"/>'
                       '</Relationships>')
            z.writestr("word/media/p.png", b"img")
            z.writestr("../../outside", b"unexpected")
        out = brief.ingest(f, self.p, "20270101")
        info = json.loads((out/"brief.json").read_text(encoding="utf-8"))
        self.assertEqual(info["paragraphs"][0]["images"], ["image-001.png"])
        self.assertEqual(info["paragraphs"][1]["links"], ["https://example.org"])
        self.assertEqual((out/"image-001.png").read_bytes(), b"img")
        self.assertFalse((self.p/"outside").exists())
        self.assertEqual(brief.ingest(f,self.p,"20270101").name,"20270101b")

    def test_text_date(self):
        f = self.p/"素材.md"
        f.write_text("挑选过的第一条\n第二条", encoding="utf-8-sig")
        out = brief.ingest(f,self.p,"20261221")
        self.assertIn("第一条",(out/"brief.json").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            brief.ingest(f,self.p,"20270229")

    def test_block_unreviewed(self):
        for key in ("facts","terms"):
            d = json.loads(self.ex.read_text(encoding="utf-8"))
            d[key][0]["status"] = "pending"
            with self.assertRaises(ValueError):
                episode.check(d)
        self.d["reviewed"] = False
        with self.assertRaises(ValueError):
            episode.documents(self.d)

    def test_stale_review(self):
        self.d["shots"][1]["say"] += "又改了一句。"
        with self.assertRaises(ValueError):
            episode.check(self.d)

    def test_subtitle_and_title(self):
        self.assertIn("\nOpenSSH",episode.subtitle("模型可以使用一个新的组件 OpenSSH"))
        self.assertIn("3.14%",episode.subtitle("数值，3.14%。"))
        self.assertIn("KV-cache",episode.subtitle("先检查 KV-cache，配置"))
        self.assertNotIn("，",episode.subtitle("一句，话"))
        with self.assertRaises(ValueError):
            episode.subtitle("超长字幕"*12)
        self.d["titles"]["B"] = "20261229 消息"
        with self.assertRaises(ValueError):
            episode.check(self.d)

    def test_packet(self):
        out = episode.pack(self.ex,self.p/"新稿")
        self.assertIn("模拟",(out/"description.txt").read_text(encoding="utf-8"))
        self.assertIn("召回率",(out/"academic-definition-check.md").read_text(encoding="utf-8"))
        with self.assertRaises(FileExistsError):
            episode.pack(self.ex,out)

    def test_opening_record(self):
        self.assertIn("本次采用 B",episode.documents(self.d)["hooks.md"])
        self.d["hook"] = "A"
        with self.assertRaises(ValueError):
            episode.check(self.d)

    def test_encoder_preflight(self):
        with patch.object(render.subprocess, "check_output", return_value=b" V..... libvpx-vp9 VP9"):
            with self.assertRaises(ValueError):
                render.check_ffmpeg("ffmpeg",True)
        encoders = b" V..... libx264 H264\n A..... aac AAC\n A..... pcm_s16le PCM\n VF.... rawvideo RAW"
        with patch.object(render.subprocess, "check_output", side_effect=[encoders,b"..C atempo A->A"]):
            render.check_ffmpeg("ffmpeg",True)

    def test_real_sources(self):
        self.d["simulation"] = False
        with self.assertRaisesRegex(ValueError,"真实选题"):
            render.card(self.d,0,self.p,render.font_path())
        render.Image.new("RGB",(1200,700),"#FFFFFF").save(self.p/"proof.png")
        self.d["shots"][0].update(asset="proof.png",credit="来源示例",detail=[100,200,600,500])
        frame = render.card(self.d,0,self.p,render.font_path())
        self.assertEqual(frame.getpixel((506,862)),(255,255,255,255))
        self.d["shots"][0]["detail"] = [0,0,1500,500]
        with self.assertRaisesRegex(ValueError,"越界"):
            render.card(self.d,0,self.p,render.font_path())

    def test_time(self):
        counts = [75]+[115]*9
        self.assertIn("00:00:44,400",render.timeline(self.d,counts))
        for frames in ([76]+[115]*9,[50]*10,[75]+[141]*9):
            with self.assertRaises(ValueError):
                render.timeline(self.d,frames)
        for mode in ("deep","digest"):
            self.d["mode"] = mode
            self.assertIn("00:02:30,000",render.timeline(self.d,[60]+[410]*9))

    def test_media_root(self):
        (self.p/"assets").mkdir()
        (self.p/"other.png").write_bytes(b"X")
        with self.assertRaises(ValueError):
            render.media(self.p/"assets","../other.png")

    def test_review(self):
        path = self.p/"trial.csv"
        review.template(path)
        self.assertEqual(review.summarize(path)["medians"]["A"]["views24"]["n"],0)
        with path.open(encoding="utf-8-sig",newline="") as f:
            rows = list(csv.reader(f))
        def update():
            with path.open("w",encoding="utf-8-sig",newline="") as f:
                csv.writer(f).writerows(rows)
            return review.summarize(path)
        for row in rows[1:]:
            a = row[2] == "A"
            row[3:] = [f"id{row[0]}", "12" if a and int(row[1])<5 else ("0" if a else "8"),
                       "25","112.1","14" if a else "10","35","-1"]
        r = update()
        self.assertEqual(r["paired_wins24"],{"A":4,"B":2,"tie":0})
        self.assertIn("复测 A",r["next"])
        for row in rows[1:]:
            row[7] = "0"
        self.assertIn("保留", update()["next"])
        rows[1][7] = ""
        self.assertIn("收集",update()["next"])
        rows[2][3] = rows[1][3]
        with self.assertRaises(ValueError):
            update()


if __name__ == "__main__":
    unittest.main()
