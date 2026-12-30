# SPDX-License-Identifier: GPL-3.0-or-later
"""Captions that follow the voice, in any script. film.py uses this file; alone it shows how the captions fall:

  python captions.py films/x            the pieces with their seconds
  python captions.py films/x --sheet    also draws them all into captions.png

The letters are set by the browser that is on the computer (Chrome, Edge, Chromium or Brave, without a window), because Blender 5.2
and most ffmpeg builds do not join Indic, Arabic or Thai letters. The fonts are the Noto fonts inside Blender, so the captions look
the same everywhere. Without a browser Blender itself draws scripts that need no joining. CAPTION_BROWSER names another browser.
"""
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender  # noqa: E402

# At 1080x1920. Buttons and text of the short-video apps cover the top 288, the bottom 672, the right 192 and the left 65 pixels.
WIDE, HIGH, BOTTOM = 690, 260, 1236         # one caption: size of its field, and the line it stands on
PER_PAGE = 40
SIZE = 66
NO_SPACES = r"\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"


def width(text):
    """Rough width: a Chinese sign counts two, a mark above or below a letter nothing."""
    return sum(0 if unicodedata.category(c) in ("Mn", "Me", "Cf") else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def words_of(line):
    """[(place in the text, end, second)] of every word of a line, from timing.json or shared out by length."""
    text, out, at = line["text"], [], 0
    for w in line.get("words") or ():
        k = text.find(w["word"], at)
        if k < 0:
            out = []
            break
        at = k + len(w["word"])
        out.append((k, at, w["start"]))
    if not out:
        long_ = line["end"] - line["start"]
        for m in re.finditer(rf"[{NO_SPACES}]|[^\s{NO_SPACES}]+", text):
            out.append((m.start(), m.end(), line["start"] + long_ * m.start() / len(text)))
    return out


def pieces(lines, seconds, most=3, widest=20):
    """[(start, end, text)]: up to three words at a time, never across a line or a comma."""
    out = []
    for n, line in enumerate(lines):
        words, group = words_of(line), []
        rows = []
        for k, w in enumerate(words):
            group.append(w)
            text = line["text"][group[0][0]:w[1]]
            following = words[k + 1] if k + 1 < len(words) else None
            signs = re.match(rf"[{NO_SPACES}]", text)
            full = following and (width(line["text"][group[0][0]:following[1]]) > widest or not signs and len(group) >= most)
            stop = re.search(r"[,;:.!?…।॥،؛؟、。，；：！？–—]['\"’”»)]*$", text)
            alone = following and k + 2 == len(words) and len(group) == most and not signs and width(line["text"][group[0][0]:words[-1][1]]) <= widest + 4
            if not following or (full or stop) and not alone:
                rows.append([group[0][2], text])
                group = []
        limit = lines[n + 1]["start"] if n + 1 < len(lines) else seconds
        for k, (start, text) in enumerate(rows):
            end = rows[k + 1][0] if k + 1 < len(rows) else min(line["end"] + .2, limit)
            out.append((max(0, start - .04), end - (.04 if k + 1 < len(rows) else 0), text.strip()))
    return out


def fonts():
    """Folder of the fonts inside Blender."""
    path = Path(blender.find()).resolve()
    for folder in (path.parent.parent / "Resources", path.parent):
        found = glob.glob(str(folder / "*" / "datafiles" / "fonts"))
        if found:
            return Path(max(found))
    return None


def browser():
    if os.environ.get("CAPTION_BROWSER") and Path(os.environ["CAPTION_BROWSER"]).exists():
        return os.environ["CAPTION_BROWSER"]
    if sys.platform == "darwin":
        for name in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser"):
            for root in ("/Applications", str(Path.home() / "Applications")):
                if Path(f"{root}/{name}.app/Contents/MacOS/{name}").exists():
                    return f"{root}/{name}.app/Contents/MacOS/{name}"
    elif os.name == "nt":
        for root in filter(None, map(os.environ.get, ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))):
            for tail in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe"):
                if (Path(root) / tail).exists():
                    return str(Path(root) / tail)
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    return None


def page(texts, scale):
    folder, faces, names = fonts(), [], []
    for file in sorted(folder.glob("*.woff2")) if folder else []:
        if file.name.startswith(("Inter", "Noto")) and "Emoji" not in file.name:
            names.append(f"'k{len(names)}'")
            heavy = "100 900" if "Variable" in file.name or file.name == "Inter.woff2" else "400"            # the browser thickens the others by itself
            faces.append(f"@font-face{{font-family:{names[-1]};src:url('{file.as_uri()}');font-weight:{heavy}}}")
    size = SIZE * scale
    return f"""<!DOCTYPE html><meta charset="utf-8"><style>{''.join(faces)}
html,body{{margin:0;background:transparent;overflow:hidden}}
div{{width:{WIDE * scale}px;height:{HIGH * scale}px;display:flex;align-items:flex-end;justify-content:center;overflow:hidden}}
p{{margin:0;padding:0 {8 * scale}px {22 * scale}px;max-width:{(WIDE - 16) * scale}px;text-align:center;font:750 {size}px/1.32 {','.join(names + ['sans-serif'])};color:#fff;
-webkit-text-stroke:{size * .15}px #111;paint-order:stroke fill;overflow-wrap:normal;text-wrap:balance}}</style>
{''.join(f'<div><p dir="auto">{html.escape(t)}</p></div>' for t in texts)}
<script>document.fonts.ready.then(()=>document.querySelectorAll('p').forEach(p=>{{let s={size};
while(s>{size}*.4&&(p.scrollWidth>{(WIDE - 1) * scale}||p.offsetHeight>{(HIGH - 2) * scale})){{s*=.94;p.style.fontSize=s+'px';p.style.webkitTextStrokeWidth=s*.15+'px'}}}}))</script>"""


def by_browser(program, texts, scale, folder):
    """Sheets of captions, one below the other, as PNG files."""
    out = []
    for n in range(0, len(texts), PER_PAGE):
        some, sheet = texts[n:n + PER_PAGE], folder / f"sheet{n}.png"
        (folder / "page.html").write_text(page(some, scale), encoding="utf-8")
        for extra in ([], ["--no-sandbox"]):            # the second try is for a computer where the browser may not shut itself in; it only opens our own page
            cmd = [program, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--default-background-color=00000000", "--force-device-scale-factor=1",
                   f"--user-data-dir={folder / 'profile'}", f"--window-size={round(WIDE * scale)},{round(HIGH * scale) * len(some)}", "--virtual-time-budget=8000",
                   f"--screenshot={sheet}", *extra, (folder / "page.html").as_uri()]
            try:
                run = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
            except subprocess.TimeoutExpired:
                sys.exit(f"{program} did not draw the captions within 5 minutes. Set CAPTION_BROWSER to another browser, or use --no-captions.")
            if sheet.exists():
                break
        else:
            sys.exit(f"{program} drew no captions: {run.stderr.decode('utf-8', 'replace').strip()[-300:]}")
        out.append((sheet, len(some)))
    return out


def by_blender(texts, scale, folder):
    known = r"[\u0000-\u058f\u1e00-\u20cf\u2100-\u214f\u2190-\u22ff\u3000-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]*"       # letters that need no joining
    hard = next((t for t in texts if not re.fullmatch(known, t)), None)
    if hard:
        sys.exit(f"'{hard}' needs a browser to set its letters. Install Chrome, Chromium, Edge or Brave (or set CAPTION_BROWSER), or use --no-captions.")
    (folder / "texts.json").write_text(json.dumps(dict(texts=texts, wide=round(WIDE * scale), high=round(HIGH * scale), size=SIZE * scale, fonts=str(fonts()))), encoding="utf-8")
    blender.inside(Path(__file__), [folder / "texts.json"], quiet=True)
    return [(folder / f"c{n + 1:04d}.png", 1) for n in range(len(texts))]


def blender_part(file):
    import bpy
    data = json.loads(Path(file).read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    r = s.render
    r.resolution_x, r.resolution_y, r.film_transparent, s.view_settings.view_transform = data["wide"], data["high"], True, "Standard"
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
    strips = s.sequence_editor_create().strips
    east = re.compile(r"[\u3000-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]")
    font = [bpy.data.fonts.load(str(Path(data["fonts"]) / n)) for n in ("Inter.woff2", "Noto Sans CJK Regular.woff2")]
    for n, text in enumerate(data["texts"], 1):
        t = strips.new_effect(f"t{n}", "TEXT", channel=1, frame_start=n, length=1)
        t.text, t.font, t.font_size, t.wrap_width, t.use_bold = text, font[bool(east.search(text))], data["size"], .96, True
        t.location, t.anchor_x, t.anchor_y, t.alignment_x = (.5, .08), "CENTER", "BOTTOM", "CENTER"
        t.use_outline, t.outline_color, t.outline_width, t.blend_type = True, (.07, .07, .07, 1), .09, "ALPHA_OVER"
    s.frame_start, s.frame_end, r.filepath = 1, len(data["texts"]), str(Path(file).parent / "c####.png")
    bpy.ops.render.render(animation=True)


def draw(texts, scale, near=None):
    """The pictures of all captions as raw RGBA bytes, and their size: ([bytes], wide, high)."""
    program = browser()
    wide, high = round(WIDE * scale), round(HIGH * scale)
    out = []
    folder = Path(tempfile.mkdtemp(prefix="part-", dir=str(near) if near else None)).resolve()     # beside the film: some Linux browsers cannot see /tmp
    try:
        for sheet, many in by_browser(program, texts, scale, folder) if program else by_blender(texts, scale, folder):
            raw = subprocess.run([blender.ffmpeg(), "-v", "error", "-i", str(sheet), "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdin=subprocess.DEVNULL, capture_output=True, check=True).stdout
            one = wide * high * 4
            if len(raw) != one * many:
                sys.exit(f"The captions came out in a wrong size ({len(raw)} bytes for {many} of {wide}x{high}). Try --no-captions and report it.")
            out += [raw[k * one:(k + 1) * one] for k in range(many)]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    empty = [t for t, raw in zip(texts, out) if not any(raw[3::4])]
    if empty:
        sys.exit(f"These captions came out empty: {empty[:3]}. Set CAPTION_BROWSER to another browser, or use --no-captions.")
    return out, wide, high


def main():
    args = blender.arguments()
    if len(args) == 1 and args[0].endswith("texts.json"):
        return blender_part(args[0])
    if not args or "--help" in args or "-h" in args:
        sys.exit(__doc__)
    film = Path(args[0])
    timing = json.loads((film / "timing.json").read_text(encoding="utf-8"))
    rows = pieces(timing["lines"], timing["seconds"])
    for a, b, t in rows:
        print(f"{a:6.2f} {b:6.2f}  {t}")
    if "--sheet" in args:
        cells, wide, high = draw([t for _, _, t in rows], .5, film)
        cells += [bytes(wide * high * 4)] * (-len(cells) % 4)
        step = wide * 4
        raw = b"".join(c[y * step:(y + 1) * step] for k in range(0, len(cells), 4) for y in range(high) for c in cells[k:k + 4])
        tall = high * len(cells) // 4
        subprocess.run([blender.ffmpeg(), "-v", "error", "-y", "-f", "lavfi", "-i", f"color=0x6a7a70:s={wide * 4}x{tall}", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{wide * 4}x{tall}", "-i", "-",
                        "-filter_complex", "overlay", "-frames:v", "1", str(film / "captions.png")], input=raw, check=True)
        print(film / "captions.png")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    main()
