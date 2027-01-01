"""Extract local briefing material without fetching links or executing embedded objects."""
import argparse
import datetime as dt
import json
import posixpath
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile


def dated(root, date):
    if len(date) != 8 or not date.isascii() or not date.isdigit():
        raise ValueError("日期格式应为 YYYYMMDD")
    dt.datetime.strptime(date, "%Y%m%d")
    root.mkdir(parents=True, exist_ok=True)
    i = 0
    while True:
        extra = "" if not i else chr(97 + i) if i < 26 else f"-{i+1}"
        folder = root / (date + extra)
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            i += 1


def extract_docx(source, out):
    with ZipFile(source) as z:
        if len(z.infolist()) > 10000 or sum(i.file_size for i in z.infolist()) > 256 * 1024**2:
            raise ValueError("请拆分过大的简报")
        def xml(name):
            raw = z.read(name)
            if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
                raise ValueError("拒绝含自定义实体的 XML")
            return ET.fromstring(raw)
        rels = {}
        relname = "word/_rels/document.xml.rels"
        if relname in z.namelist():
            for rel in xml(relname):
                rels[rel.get("Id")] = (rel.get("Target", ""), rel.get("TargetMode") == "External")
        pics = {}
        for name in z.namelist():
            if name.startswith("word/media/") and not name.endswith("/"):
                ext = Path(name).suffix.lower()
                if ext not in {".jpg", ".jpeg", ".gif", ".png", ".webp", ".bmp", ".tif", ".tiff", ".emf", ".wmf", ".svg"}:
                    continue
                target = out / f"image-{len(pics)+1:03}{ext}"
                target.write_bytes(z.read(name))
                pics[name] = target.name
        paragraphs = []
        for p in xml("word/document.xml").iterfind(".//{*}p"):
            bits, links, images = [], [], []
            for el in p.iter():
                tag = el.tag.split("}")[-1]
                if tag == "t":
                    bits.append(el.text or "")
                elif tag in ("br", "tab"):
                    bits.append(" ")
                elif tag in ("blip", "imagedata", "hyperlink"):
                    key = next((v for k, v in el.attrib.items() if k.split("}")[-1] in ("id", "embed", "link")), None)
                    path, external = rels.get(key, ("", False))
                    if external and path.startswith(("http://", "https://")):
                        links.append(path)
                    elif not external:
                        name = posixpath.normpath(posixpath.join("word", path)).lstrip("/")
                        if name in pics:
                            images.append(pics[name])
            if bits or images or links:
                paragraphs.append(dict(text="".join(bits).strip(), images=images, links=links))
        return dict(paragraphs=paragraphs, media=list(pics.values()))


def ingest(source, root, date):
    ext = source.suffix.lower()
    if ext not in (".txt", ".md", ".docx") or not source.is_file():
        raise ValueError("需要本地 DOCX、Markdown 或 TXT")
    out = dated(root, date)
    if ext == ".docx":
        data = extract_docx(source, out)
    else:
        data = dict(paragraphs=[dict(text=x, images=[], links=[]) for x in
                                source.read_text(encoding="utf-8-sig").splitlines() if x.strip()], media=[])
    if not data["paragraphs"]:
        raise ValueError("正文为空，请检查原稿或对扫描件使用 OCR")
    (out / "brief.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--root", type=Path, default=Path("runs"))
    parser.add_argument("--date", required=True)
    args = parser.parse_args()
    try:
        print(ingest(args.source, args.root, args.date))
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError) as error:
        parser.error(str(error))
