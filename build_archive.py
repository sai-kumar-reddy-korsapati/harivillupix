"""Refresh the searchable text, reading view and offline ZIP without network access."""
from pathlib import Path
from html import escape
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import re

root = Path(__file__).resolve().parent
kit = root / 'thekitiki'
package = root / 'package'

def files(folder):
    return sorted(p for p in folder.rglob('*') if p.is_file()
                  and '__pycache__' not in p.parts and p.suffix != '.pyc')

def checked(name, data):
    if name.endswith(('.html','.js','.css','.json','.md','.txt','.py')):
        if re.search(rb'aisarva\.com|aisarva-labs/|instagram\.com/', data, re.I):
            raise ValueError(f'Upstream reference in {name}')
    return data

library = kit / 'library.html'
def embed(m):
    return m[1]+escape((kit/m[2]).read_text())+'</pre>'
content, n = re.subn(r'(<a href="((?:examples|skills)/[^"]+)" download>Save file</a><pre>).*?</pre>',
                     embed, library.read_text(), flags=re.S)
assets = files(kit/'examples') + files(kit/'skills')
assert n == sum(p.suffix not in ('.jpg','.wav') for p in assets)
library.write_text(content)

guide = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Kitiki · Reading guide</title>
<style>body{max-width:44rem;margin:auto;padding:4vw 6vw;background:#f6f3eb;color:#1f2826;font:18px/1.65 system-ui}h1,h2,h3{line-height:1.18;margin-top:1.5em}a{color:#125e56;text-underline-offset:3px}code{overflow-wrap:anywhere}</style>
<a href="index.html">← The Kitiki</a> · <a href="index.md">Markdown</a>''']
for line in (kit/'index.md').read_text().splitlines():
    if not line: continue
    level = len(line)-len(line.lstrip('#'))
    tag = f'h{level}' if level else 'p'
    text = escape(line[level:].strip())
    text = re.sub(r'\[([^]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', text)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    guide.append(f'<{tag}>{text}</{tag}>')
(kit/'guide.html').write_text('\n'.join(guide)+'</html>\n')

def offline(text):
    return (text.replace('href="../">← HarivilluPix','href="guide.html">← Reading guide')
            .replace('<a href="thekitiki.zip" download>Download offline ZIP ↓</a>', '<a href="library.html">Offline library</a>')
            .replace('<a href="thekitiki.zip" download>Download the ZIP</a> and open the extracted folder.', 'Open the extracted folder containing skills/.')
            .replace('<a href="thekitiki.zip" download>Download the offline ZIP</a> and extract it. ', '')
            .replace('[Download the offline ZIP](thekitiki.zip) · ', '')
            .replace('<a href="thekitiki.zip">Download the offline ZIP</a> · ', '')
            .replace('Extract thekitiki.zip if needed. ', '')
            .replace('extract the offline ZIP and open','open')
            .replace('Extract the ZIP first. ', '')
            .replace('href="LICENSE"', 'href="../LICENSE"')
            .replace('href="skills/', 'href="../skills/')
            .replace('href="examples/', 'href="../examples/')
            .replace('src="examples/', 'src="../examples/')
            .replace('src="skills/', 'src="../skills/'))

entries = {}
for p in files(package):
    name = p.relative_to(package).as_posix()
    entries[name] = p.read_bytes() if name.startswith('source/') else checked(name,p.read_bytes())
for p in assets + [kit/'LICENSE'] + files(kit/'media'):
    name = p.relative_to(kit).as_posix()
    if name.startswith('media/'): name = 'website/'+name
    entries[name] = checked(name,p.read_bytes())
for name in ('index.html','library.html','guide.html','index.md','llms.txt','studio.js','style.css'):
    data = offline((kit/name).read_text())
    assert 'thekitiki.zip' not in data, name
    entries['website/'+name] = checked(name,data.encode())
with ZipFile(kit/'thekitiki.zip','w',ZIP_DEFLATED) as archive:
    for name,data in entries.items():
        archive.writestr(ZipInfo('thekitiki-offline/'+name),data,compress_type=ZIP_DEFLATED)
print(len(entries),'files in offline package')
