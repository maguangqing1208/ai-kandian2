"""Offline end-to-end test. Temporary synthetic sound is a non-musical test signal."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave
from fractions import Fraction

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import render


def main():
    ff = shutil.which(os.getenv("KANDIAN_FFMPEG","ffmpeg"))
    probe = shutil.which(os.getenv("KANDIAN_FFPROBE","ffprobe"))
    if not ff or not probe:
        sys.exit("需要完整的 ffmpeg、ffprobe")
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        d = json.loads((ROOT/"examples/inbox.json").read_text(encoding="utf-8"))
        subprocess.run([ff,"-v","error","-f","lavfi","-i","testsrc2=size=320x240:rate=25",
                        "-t","6","-c:v","libx264",str(p/"clip.mp4")],check=True)
        d["shots"][1].update(asset="clip.mp4", start=0.5, credit="本地测试信号")
        plan = p/"plan.json"
        plan.write_text(json.dumps(d,ensure_ascii=False),encoding="utf-8")
        for i in range(1,11):
            n = 60 if i==1 else 115
            with wave.open(str(p/f"{i:03}.wav"),"wb") as w:
                w.setparams((1,2,24000,0,"NONE","not compressed"))
                w.writeframes(b"\x08\x00\xf8\xff"*(n*480))
        movie = render.run(plan,p/"cut",False,p)
        result = json.loads(subprocess.check_output([probe,"-v","error","-show_streams","-of","json",str(movie)]))
        video, audio = result["streams"]
        assert (video["codec_name"],video["width"],video["height"])==("h264",1080,1920)
        assert Fraction(video["r_frame_rate"])==25 and audio["codec_name"]=="aac"
        assert abs(float(video["duration"])-43.8)<0.05
        assert abs(float(audio["duration"])-43.8)<0.08
        assert "00:00:43,800" in (p/"cut/subtitles.srt").read_text(encoding="utf-8")
        print("PASS: 1080x1920 H.264 + AAC, 25 fps, 43.8 s, 10 cues")


if __name__ == "__main__":
    main()
