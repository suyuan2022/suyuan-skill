#!/usr/bin/env python3
"""给 figure-page 做的页面自查：跑页面里的 PageCheck()，再截整页图、切成一屏一屏。

用法：python3 check.py <页面.html> [--width 1440] [--out <截图目录>]
输出：量得出来的毛病（没有就说没有），以及每张截图的路径。截图要自己打开看一遍。
"""
import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

CHROMES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "chromium", "chromium-browser",
]


def find_chrome():
    for c in CHROMES:
        if Path(c).exists() or shutil.which(c):
            return c
    sys.exit("没找到 Chrome 或 Chromium，装一个再跑。")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--out")
    a = ap.parse_args()

    page = Path(a.page).resolve()
    if not page.exists():
        sys.exit(f"找不到页面：{page}")
    out = Path(a.out).resolve() if a.out else Path(tempfile.gettempdir()) / "figure-page-shots" / page.stem
    out.mkdir(parents=True, exist_ok=True)
    chrome = find_chrome()
    profile = Path(tempfile.gettempdir()) / "figure-page-chrome"
    url = "file://" + quote(str(page))
    base = [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}", "--virtual-time-budget=4000"]

    # 自查的规矩只认 kit/example.html 里那一份：取出来，临时接到被查页面的末尾再跑。
    # 这样页面自己带的那份过期了、被改了、被删了，查出来的结果都一样。
    kit = (Path(__file__).resolve().parent / "example.html").read_text(encoding="utf-8")
    start, end = kit.index("window.PageCheck = function"), kit.rindex("</script>")
    src = page.read_text(encoding="utf-8")
    # 临时文件放在截图目录里，不往页面所在的目录写东西；加一行 <base>，页面引用的相对路径图片照样找得到。
    probe = out / f".figure-page-check.{page.stem}.html"
    cut = src.rfind("</body>")
    cut = len(src) if cut < 0 else cut
    body = src[:cut] + "<script>\n" + kit[start:end] + "</script>\n" + src[cut:]
    head = re.search(r"<head[^>]*>", body, re.I)
    tag = '<base href="file://' + quote(str(page.parent)) + '/">'
    body = body[:head.end()] + tag + body[head.end():] if head else tag + body
    probe.write_text(body, encoding="utf-8")
    try:
        dom = subprocess.run(base + [f"--window-size={a.width},900", "--dump-dom", "file://" + quote(str(probe)) + "?check=1"],
                             capture_output=True, text=True, timeout=120).stdout
    finally:
        probe.unlink(missing_ok=True)
    m = re.search(r'<pre id="page-check"[^>]*data-height="(\d+)"[^>]*>(.*?)</pre>', dom, re.S)
    if not m:
        sys.exit("自查没有跑出结果：用浏览器直接打开页面，看看是不是页面本身打不开。")
    height = int(m.group(1))
    c = re.search(r'<pre id="page-check"[^>]*data-cuts="([^"]*)"', dom)
    cuts = sorted({int(x) for x in c.group(1).split(",") if x.strip().isdigit()}) if c else []
    issues = json.loads(html.unescape(m.group(2)))

    full = out / "full.png"
    subprocess.run(base + [f"--window-size={a.width},{height}", f"--screenshot={full}", url],
                   capture_output=True, timeout=120)

    print(f"页面：{page}")
    print(f"整页高 {height} 像素，约 {height / 900:.1f} 屏（按 {a.width}×900 的窗口算）")
    if issues:
        print(f"\n量出 {len(issues)} 处毛病：")
        for s in issues:
            print("  - " + s)
    else:
        print("\n量得出来的毛病：没有。")

    shots = [full]
    try:
        from PIL import Image
        im = Image.open(full)
        w, h = im.size
        for old in out.glob("screen-*.png"):
            old.unlink()
        # 尽量切在两张卡片之间的空当上，不把一张图从中间劈开；一张最多 1500 高，找不到空当才硬切。
        scale = h / height if height else 1
        gaps = [int(y * scale) for y in cuts]
        shots, y, i = [], 0, 0
        while y < h:
            ok = [g for g in gaps if y + 500 <= g <= y + 1500]
            nxt = h if h - y <= 1500 else (max(ok) if ok else y + 1400)
            i += 1
            p = out / f"screen-{i:02d}.png"
            im.crop((0, y, w, nxt)).save(p)
            shots.append(p)
            y = nxt
    except ImportError:
        print("\n（没装 Pillow，只出整页一张图；想切成一屏一屏就 pip install pillow）")
    print("\n截图（逐张打开看：有没有空一大片、挤在一起、对不齐、一眼看不出在讲什么）：")
    for p in shots:
        print(f"  {p}")
    if shots != [full]:
        print(f"整页一张：{full}")


if __name__ == "__main__":
    main()
