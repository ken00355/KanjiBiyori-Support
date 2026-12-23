#!/usr/bin/env python3
"""アプリのリポジトリから、サイトで使う漢字の読みと筆順を取り込む。

使い方: python3 tools/import_app_data.py <アプリのリポジトリ> 4
結果: tools/data/grade4.json（学年別漢字の字・読み・筆順の SVG パス）
筆順は KanjiVG（CC BY-SA 3.0）をもとにしたデータなので、結果にも同じライセンスが付く。
"""
import json
import re
import sys
from pathlib import Path


def num(v):
    return f"{round(v, 1):g}"


def main():
    app, grade = Path(sys.argv[1]), sys.argv[2]
    glyphs = json.loads((app / "ThirdParty/KanjiVG/KanjiVGStrokes.json").read_text("utf-8"))
    strokes = {k["character"]: k["strokes"] for k in glyphs["kanji"]}
    readings = {}
    for path in sorted((app / "KanjiApp_4").glob("ReadingExamples*.swift")):
        for line in path.read_text("utf-8").splitlines():
            m = re.match(r"\s*(\S) \| (\S+):([音訓]) \| ", line)
            if m and m[1] != "字":
                readings.setdefault(m[1], []).append([m[2], m[3]])
            # 先に整備した20字は Swift の式で書かれている
            m = re.search(r'\.init\(character: "(.)"', line)
            if m:
                char = m[1]
            m = re.search(r'\.init\(id: "(.+?)", kind: \.(on|kun)', line)
            if m:
                readings.setdefault(char, []).append([m[1], "音" if m[2] == "on" else "訓"])
    order = [c for c in (app / f"tools/grade{grade}_kanji.txt").read_text("utf-8") if not c.isspace()]
    out = []
    for c in order:
        out.append({"c": c, "r": readings[c], "s": [path_of(s) for s in strokes[c]]})
    dest = Path(__file__).parent / "data" / f"grade{grade}.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace('},{"c"', '},\n{"c"') + "\n", "utf-8")
    print(len(out), "字", dest)


def path_of(s):
    x, y = s["start"]
    return f"M{num(x)},{num(y)}" + "".join("C" + " ".join(num(v) for v in seg) for seg in s["curves"])


if __name__ == "__main__":
    main()
