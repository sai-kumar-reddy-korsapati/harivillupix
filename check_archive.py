from html.parser import HTMLParser
from urllib.parse import urlsplit
from pathlib import Path
import zipfile, tempfile
class Links(HTMLParser):
 def __init__(self,path):
  super().__init__();self.urls=[];self.ids=set();self.feed(path.read_text())
 def handle_starttag(self,t,attrs):
  for key,v in attrs:
   if key=='id':self.ids.add(v)
   if key in ('href','src','poster'):self.urls.append(v)
def check(root):
 docs={p.resolve():Links(p) for p in root.glob('*.html')}
 count=0
 for p,page in docs.items():
  for link in page.urls:
   u=urlsplit(link)
   assert not u.netloc,link
   f=(p.parent/u.path).resolve() if u.path else p
   if f.is_dir(): f=f/'index.html'
   assert f.is_file(),(p,link)
   if u.fragment:assert u.fragment in docs[f].ids,(p,link)
   count+=1
 print(root,count,'valid references')
check(Path('thekitiki'))
with tempfile.TemporaryDirectory() as temp:
 with zipfile.ZipFile('thekitiki/thekitiki.zip') as z:
  assert not z.testzip();z.extractall(temp)
 root=Path(temp)/'thekitiki-offline'
 check(root/'website')
