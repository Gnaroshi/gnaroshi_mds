#!/usr/bin/env python3
"""Print reader-visible punctuation and footer candidates for a notebook review."""
import argparse
import posixpath
import re
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def relationship_map(package, part):
    path = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")
    if path not in package.namelist():
        return {}
    return {
        item.get("Id"): posixpath.normpath(posixpath.join(posixpath.dirname(part), item.get("Target"))).lstrip("/")
        for item in ET.fromstring(package.read(path))
        if item.get("TargetMode") != "External"
    }


def inspect(path):
    repeated = defaultdict(set)
    with ZipFile(path) as package:
        part = "ppt/presentation.xml"
        presentation = ET.fromstring(package.read(part))
        height = int(presentation.find("p:sldSz", NS).get("cy"))
        targets = relationship_map(package, part)
        slides = presentation.findall("p:sldIdLst/p:sldId", NS)
        for number, slide in enumerate(slides, 1):
            part = targets[slide.get(f"{{{NS['r']}}}id")]
            page = ET.fromstring(package.read(part))
            for paragraph in page.findall(".//a:p", NS):
                text = "".join(x.text or "" for x in paragraph.findall(".//a:t", NS)).strip()
                if any(symbol in text for symbol in ("·", "→")):
                    print(f"{number}장  기호 확인  {text}")
            for shape in page.findall(".//p:sp", NS):
                text = " ".join(x.text or "" for x in shape.findall(".//a:t", NS)).strip()
                if not text:
                    continue
                offset = shape.find("p:spPr/a:xfrm/a:off", NS)
                placeholder = shape.find("p:nvSpPr/p:nvPr/p:ph", NS)
                is_footer = placeholder is not None and placeholder.get("type") == "ftr"
                if is_footer or (offset is not None and int(offset.get("y")) >= height * 0.85):
                    if not re.fullmatch(r"[\d\s/]+", text):
                        repeated[text].add(number)
                if re.fullmatch(r"(?:근거|출처|sources?|references?)\s*[:：]?", text, re.I):
                    print(f"{number}장  독립 출처 라벨  {text}")
    for text, numbers in repeated.items():
        if len(numbers) > 1:
            print(f"{','.join(map(str, sorted(numbers)))}장  반복 하단 문구  {text}")
    print(f"본문 {len(slides)}장 검사. 수식과 인용은 문맥에서 확인. 그림 내부와 마스터는 렌더링에서 확인.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("presentation", type=Path)
    inspect(parser.parse_args().presentation)
