"""Make portrait preview cards, cue-aligned SRT, and one local video. Never publishes."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import wave

from PIL import Image, ImageDraw, ImageFont, ImageOps
from episode import documents, field, require, subtitle, WINDOWS

FPS, RATE = 25, 24000
STEP = RATE // FPS
DARK, TEXT, MINT, HOT = "#0C1725", "#F6F7F0", "#79E2C4", "#FF8B71"


def media(root, ref):
    path = (root / ref).resolve()
    require(path.is_relative_to(root.resolve()) and path.is_file(), f"素材必须在项目目录内 {ref}")
    return path


def font_path():
    choices = [os.getenv("KANDIAN_FONT"), "C:/Windows/Fonts/msyhbd.ttc",
               "/System/Library/Fonts/PingFang.ttc",
               "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
               "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
    for f in choices:
        if f and Path(f).is_file():
            return f
    raise ValueError("请设置 KANDIAN_FONT 指向支持中文的 TTF/TTC/OTF 字体")


def card(d, i, root, font):
    s = d["shots"][i]
    canvas = Image.new("RGBA", (1080, 1920), DARK)
    draw = ImageDraw.Draw(canvas)
    def text(x, y, value, size, color=TEXT, width=846, min_size=44, anchor="mm"):
        for fs in range(size, min_size-1, -2):
            face = ImageFont.truetype(font, fs)
            if draw.textlength(value, font=face) <= width:
                draw.text((x,y), value, font=face, fill=color, anchor=anchor)
                return
        raise ValueError(f"镜头 {i+1} 文字太宽，请缩短 {value}")
    draw.rounded_rectangle((78,135,250,200), radius=14, fill=MINT)
    text(164,165,"AI 看点",36,DARK,165,32)
    text(934,169, f"{i+1:02}   /   {len(d['shots']):02}", 32, MINT, 230, 28, "rm")
    text(506,306,s["head"],78,min_size=52)
    if d.get("simulation"):
        text(506,417,"模拟示例  /  非产品实测",36,HOT,min_size=32)
    if "asset" in s:
        path = media(root, field(s,"asset"))
        field(s,"credit")
        if path.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv"):
            require(math.isfinite(float(s.get("start",0))) and float(s.get("start",0)) >= 0,"视频起点无效")
            draw.rectangle((78,472,933,1251), fill=(0,0,0,0))
        else:
            with Image.open(path) as im:
                im = ImageOps.exif_transpose(im).convert("RGBA")
                if "detail" in s:
                    x,y,r,b = s["detail"]
                    require(0 <= x < r <= im.width and 0 <= y < b <= im.height, "原图局部越界")
                    im = im.crop((x,y,r,b))
                im = ImageOps.contain(im,(856,780),Image.Resampling.LANCZOS)
                canvas.alpha_composite(im, (506-im.width//2,862-im.height//2))
        text(506,1315,s["credit"],33,MINT,856,29)
    else:
        require(d.get("simulation") is True, "真实选题每个镜头都需有核对过的本地素材")
        text(506,606,field(s,"number"),170,MINT,846,76)
        text(506,770,field(s,"label"),54)
        if s.get("grid"):
            red = s["grid"]["highlight"]
            require(type(red) is int and 0 <= red <= 100, "百格图标记数越界")
            for k in range(100):
                x,y = 301+42*(k%10),860+42*(k//10)
                draw.rounded_rectangle((x,y,x+31,y+31),radius=6,fill=HOT if k>=100-red else MINT)
            text(506,1332,field(s["grid"],"legend"),34,TEXT,838,30)
        else:
            draw.line((330,966,682,966),MINT,5)
            text(506,1092,field(s,"detail_text"),44,TEXT,835,36)
    draw.rounded_rectangle((64,1390,951,1618),radius=28,fill="#182E43")
    lines = subtitle(s["caption"]).splitlines()
    for j, line in enumerate(lines):
        text(506,1500 + 79*j - 39*(len(lines)-1),line,60,TEXT,830,50)
    draw.rounded_rectangle((78,1678,934,1687),radius=4,fill="#324255")
    draw.rounded_rectangle((78,1678,78+int(856*(i+1)/len(d["shots"])),1687),radius=4,fill=MINT)
    return canvas


def timestamp(frame):
    seconds, ms = divmod(frame*1000 // FPS, 1000)
    hours, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{hours:02}:{m:02}:{s:02},{ms:03}"


def timeline(d, frames):
    require(len(frames)==len(d["shots"]) and all(n>0 for n in frames), "镜头与音轨不匹配")
    require(frames[0] <= FPS*3, f"首句 {frames[0]/FPS:.2f} 秒，需缩短并重新核查")
    t, cues = 0, []
    for i,(s,n) in enumerate(zip(d["shots"], frames),1):
        cues.append(f"{i}\n{timestamp(t)} --> {timestamp(t+n)}\n{subtitle(s['caption'])}\n")
        t += n
    lo,hi = WINDOWS[d["mode"]]
    require(lo*FPS <= t <= hi*FPS, f"实测 {t/FPS:.2f} 秒，需在 {lo}–{hi} 秒内。改稿并重新核查。")
    return "\n".join(cues)


def audio(d, out, voice_dir, ff):
    counts = []
    with wave.open(str(out/"master.wav"),"wb") as dst:
        dst.setparams((1,2,RATE,0,"NONE","not compressed"))
        for i, s in enumerate(d["shots"],1):
            if voice_dir is None:
                src = out / f"{i:03}.mp3"
                subprocess.run([sys.executable,"-m","edge_tts","--voice","zh-CN-YunxiNeural",
                                "--text",s["say"],"--write-media",str(src)], check=True)
            else:
                src = media(voice_dir, f"{i:03}.wav")
            cmd = [ff,"-v","error","-nostdin","-i",str(src),"-vn"]
            if voice_dir is None:
                cmd += ["-af","atempo=1.18"]
            raw = subprocess.check_output(cmd+["-ac","1","-ar",str(RATE),"-f","s16le","pipe:1"])
            require(len(raw) > 0 and any(raw), f"第 {i} 段配音为空")
            count = math.ceil(len(raw)/(STEP*2))
            dst.writeframes(raw.ljust(count*STEP*2, b"\0"))
            counts.append(count)
    return counts


def check_ffmpeg(ff, online):
    # Fail before sending any text to the voice service if the local encoder is incomplete.
    listing = subprocess.check_output([ff, "-hide_banner", "-encoders"], stderr=subprocess.STDOUT)
    names = {line.split()[1] for line in listing.splitlines() if len(line.split()) > 1}
    require({b"libx264", b"aac", b"pcm_s16le", b"rawvideo"} <= names,
            "FFmpeg 缺少编码器，请使用含 libx264、aac、pcm_s16le、rawvideo 的完整版")
    if online:
        filters = subprocess.check_output([ff, "-hide_banner", "-filters"], stderr=subprocess.STDOUT)
        require(b" atempo " in filters, "FFmpeg 缺少 atempo 调速滤镜")


def run(plan, out, preview, voice_dir):
    plan, out = plan.resolve(), out.resolve()
    root = plan.parent
    d = json.loads(plan.read_text(encoding="utf-8-sig"))
    docs = documents(d)
    font = font_path()
    if not preview:
        ff = shutil.which(os.getenv("KANDIAN_FFMPEG", "ffmpeg"))
        require(ff, "需完整 FFmpeg，或设置 KANDIAN_FFMPEG 为可执行文件路径")
        check_ffmpeg(ff, voice_dir is None)
    out.mkdir(parents=True, exist_ok=False)
    for name, content in docs.items():
        (out/name).write_text(content+"\n",encoding="utf-8")
    for i,s in enumerate(d["shots"]):
        frame = card(d,i,root,font)
        if "asset" in s and frame.getpixel((78,472))[3]==0 and preview:
            ImageDraw.Draw(frame).text((506,862),"视频占位 · 需检查实际片段",fill=TEXT,
                                        font=ImageFont.truetype(font,40),anchor="mm")
        frame.save(out/f"{i:03}.png")
    if preview:
        return out
    counts = audio(d,out,voice_dir,ff)
    (out/"subtitles.srt").write_text(timeline(d,counts),encoding="utf-8")
    concat = []
    for i,(s,n) in enumerate(zip(d["shots"], counts)):
        path = media(root,s["asset"]) if "asset" in s else None
        clip = path and path.suffix.lower() in (".mp4",".mov",".webm",".mkv")
        cmd = [ff,"-v","error","-nostdin","-n","-loop","1","-framerate","25","-i",f"{i:03}.png"]
        if clip:
            cmd += ["-ss",str(float(s.get("start",0))),"-i",str(path),
                    "-filter_complex","[1:v]fps=25,scale=856:780:force_original_aspect_ratio=decrease,"
                    "pad=1080:1920:506-iw/2:862-ih/2:color=0x0C1725,setsar=1[clip];"
                    "[clip][0:v]overlay=0:0:shortest=1[v]", "-map","[v]"]
        seg = f"{i:03}.mp4"
        subprocess.run(cmd+["-frames:v",str(n),"-an","-c:v","libx264","-crf","18","-pix_fmt","yuv420p",
                            "-r","25","-video_track_timescale","25000",seg],cwd=out,check=True)
        # Decode the encoded result. A clip that ran out too early must not silently shift later cuts.
        frames = subprocess.check_output([ff,"-v","error","-nostdin","-i",seg,"-vf","scale=1:1",
                                          "-threads","1","-pix_fmt","gray","-f","rawvideo","pipe:1"], cwd=out)
        require(len(frames)==n,f"第 {i+1} 段视频素材不足或解码失败")
        concat.append(f"file '{seg}'\n")
    (out/"parts.txt").write_text("".join(concat),encoding="ascii")
    name = d["date"]+"_AI看点_"+d["hook"]+".mp4"
    subprocess.run([ff,"-v","error","-nostdin","-n","-f","concat","-safe","1","-i","parts.txt",
                    "-i","master.wav","-map","0:v","-map","1:a","-c:v","copy","-c:a","aac",
                    "-ar","48000","-ac","2","-b:a","192k","-movflags","+faststart",name],check=True,cwd=out)
    for i in range(len(counts)):
        (out/f"{i:03}.mp4").unlink()
    (out/"parts.txt").unlink()
    return out/name


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    p.add_argument("new_folder",type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--preview",action="store_true",help="仅输出分镜图，不联网")
    group.add_argument("--yunxi",action="store_true",help="将核准的逐句口播发给微软 Edge 语音服务")
    group.add_argument("--voice-dir",type=Path,help="已有最终速度的 001.wav、002.wav 等")
    args = p.parse_args()
    try:
        print(run(args.plan,args.new_folder,args.preview,args.voice_dir))
    except (ValueError,KeyError,OSError,TypeError,AttributeError,subprocess.CalledProcessError) as exc:
        p.error(str(exc))
