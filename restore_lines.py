import csv,re,hashlib
from pathlib import Path
from bs4 import BeautifulSoup as BS
p=Path("data/clean")
rows=list(csv.DictReader((p/'review.csv').open(encoding='utf-8-sig',newline=''),delimiter=';'))
todo=[r for r in rows if r['breaks']=='вероятна утрата']
urls=list(dict.fromkeys(r['source_url'] for r in todo))
cache=Path('data/raw/originals')
cache.mkdir(exist_ok=True)
from bs4 import NavigableString, Comment
from functools import lru_cache

@lru_cache(None)
def original(url):
    name=url.split('/')[-1]
    ref=url
    if name=='pejzazhnaya-lirika-2.html':
        return (cache/'kibirov.txt').read_text(encoding='utf-8-sig'),url
    if name=='stihi-798.html':
        return (cache/'znamlit.txt').read_text(encoding='utf-8-sig'),'https://znamlit.ru/publication.php?id=2846'
    if name=='chetyre-stihotvoreniya-4.html':
        path=cache/'nm.html'
        ref='https://www.nm1925.ru/articles/2006/200604/chetyre-stikhotvoreniya-2398/'
    else:
        path=cache/('magazines.gorky.media_'+name)
    doc=BS(path.read_text(encoding='utf8'),'html.parser')
    article=doc.template or doc.body
    for node in article.select('style,script'):
        node.decompose()
    lines=[]
    for node in article.descendants:
        if isinstance(node,Comment):
            continue
        if isinstance(node,NavigableString):
            s=str(node)
            lines.append(s if node.find_parent('pre') else re.sub(r'\s+',' ',s))
        elif node.name in ('p','br','div','dir','pre'):
            lines.append('\n')
    return ''.join(lines),ref

def tokens(s):
    return list(re.finditer(r'[^\W_]+',s))
def key(t):
    return t.group()
def restore(r):
    source,ref=original(r['source_url'])
    t=r['text']
    a,b=tokens(t),tokens(source)
    aa,bb=list(map(key,a)),list(map(key,b))
    starts=[i for i in range(len(bb)) if bb[i:i+len(aa)]==aa]
    if len(starts)!=1:
        return None,'нет точного совпадения'
    start=starts[0]
    b=b[start:start+len(a)]
    edits=[]
    for j in range(1,len(a)):
        gap=source[b[j-1].end():b[j].start()]
        if '\n' not in gap:continue
        left,right=a[j-1].end(),a[j].start()
        if '\n' in t[left:right]:continue
        spaces=list(re.finditer(r'\s+',t[left:right]))
        if not spaces:return None,'нет пробела'
        # Выбираем пробел по позиции знаков препинания в оригинале.
        where=len(''.join(gap.split('\n')[0].split()))
        choices=[s for s in spaces if len(''.join(t[left:left+s.start()].split()))==where]
        if len(choices)!=1:return None,'проверить пунктуацию'
        space=choices[0]
        edits.append((left+space.start(),left+space.end()))
    for left,right in reversed(edits):
        t=t[:left]+'\n'+t[right:]
    return t,len(edits)

# Используем только порядок строк. Разбивку на строфы не предполагаем.
def save(file, fields, data):
    with file.open('w', encoding='utf-8-sig', newline='') as f:
        writer=csv.DictWriter(f, fieldnames=fields, delimiter=';')
        writer.writeheader()
        writer.writerows(data)

def main():
    report=[]
    updated={}
    for row in todo:
        t, result=restore(row)
        before=row['text']
        if t:
            assert t.split()==before.split()
            assert t.count('\n')-before.count('\n')==result
            assert max(map(len,t.splitlines()))<100
            updated[row['id']]=t
        report.append(dict(id=row['id'],status='восстановлено' if t else result,
                           added=result if t else 0,reference=original(row['source_url'])[1],
                           original_sha256=hashlib.sha256(before.encode()).hexdigest()))
    save(Path('results/restoration.csv'),list(report[0]),report)
    for name in ['professional','corpus']:
        with (p/(name+'.csv')).open(encoding='utf-8-sig', newline='') as f:
            data=list(csv.DictReader(f,delimiter=';'))
        for r in data:
            if r['id'] in updated:
                assert r['text'].split()==updated[r['id']].split()
                r['text']=updated[r['id']]
        save(p/(name+'_restored.csv'),list(data[0]),data)
    print(len(updated),sum(r['added'] for r in report))

if __name__=='__main__':
    main()

