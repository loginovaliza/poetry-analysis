from pathlib import Path
import csv,re,html,collections,random
import json
rules = json.loads(Path('data/private_rules.json').read_text(encoding='utf-8-sig'))
excluded_ids = set(rules['excluded_ids'])
C=collections.Counter
root=Path('data/raw')
st=root/'stihi_ru'
def read(p):return p.read_text(encoding='utf-8-sig')
rows=[x.split('\t') for x in read(st/'newmetadata.csv').splitlines()[1:]]
pub=list(csv.reader(read(Path('results/publications.csv')).splitlines(),delimiter=';'))[1:]
def mag(r):return read(root/'Magazines/texts'/r[10])

from datetime import datetime
# В реестре год относится к публикации, а не к написанию.
out=Path('data/clean')
out.mkdir(exist_ok=True)
def save(file,header,items):
    with open(file,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(header.split())
        w.writerows(items)

def clean(t):
    t=html.unescape(t).replace('\xa0',' ').replace('\u200b','')
    t=re.sub(r'<!--.*?-->|<(style|script)\b.*?</\1>','',t,flags=re.I|re.S)
    t=re.sub(r'<br\s*/?>','\n',t,flags=re.I)
    t=re.sub(r'</?[a-zA-Z][^>]*>','',t)
    t='\n'.join(re.sub('[ \t]+',' ',l.strip()) for l in t.splitlines())
    t=re.sub(r'(?im)^(?:г\. )?Екатеринбург$|^(?:\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{1,2} [а-я]+ (?:19|20)\d\d|(?:19|20)\d\d)\s*г?\.?$','',t)
    return re.sub('\n{3,}','\n\n',t).strip(' \n∙')

def key(t):
    return re.sub('[^а-яa-z0-9]','',t.lower().replace('ё','е'))

records=[]; audit=[]; rejected=[]; seen={}
def add(uid,author,title,year,text,url,group,origin):
    t=clean(text)
    lines=[x for x in t.splitlines() if x.strip()]
    problem=r'(?i)вольное переложение|из поэмы|по мотивам|опубл\.|пароди[яию]|перевод с |перев[оё]д[: ]+из|подражание|вольный перевод|\bпоэма\b|отрывок|фрагмент|продолжение следует|из цикла|публикация |об авторе|прим\.|примечани|редакци|сноск|родил(?:ся|ась) в \d|https?://|www\.|©|<[^>]+>|\[\s*…\s*\]|\* *\* *\*|�'
    reason=''
    if uid in excluded_ids:
        reason='совпадает начало двух версий, требуется сверка'
    elif re.search(problem,title+'\n'+t) or len(key(t))<35:
        reason='проверить жанр, примечания или полноту'
    elif group=='stihi_ru' and (re.search(r'(?i)\d|[a-z]{4}|_{2}|\.{6}|\*|перевод|подраж|стилизац|посвящ|продолж|конкурс|передел|эпиграф|парод|романс|глава|куплет|аккорд|сборник|рецензи|вариант|\.ру\b|\bиз серии',title+'\n'+t) or len(lines)<4 or max(map(len,lines))>110 or len(lines)>100 or re.search(r'(?im)^\s*(?:\d+|[IVX]+|\*+|[-_=]{4,})\s*$|песня|перевод|цикл|посвящается|стихи из|проза|припев|часть \d|\bиз книги|\bавтор:|[а-я][а-я]+\.ru',title+'\n'+t)):
        reason='сомнительный формат или состав'
    elif key(t) in seen:
        reason='повтор '+seen[key(t)]
    if reason:
        rejected.append([uid,reason]);return
    seen[key(t)]=uid
    loss=len(lines)<3 or max(map(len,lines))>100 or len(t)/len(lines)>65
    records.append([uid,author,title,year,t,url,group])
    audit.append([uid,origin,len(lines),max(map(len,lines)),'вероятна утрата' if loss else 'нет явных признаков'])

# Ручные границы для журнальных публикаций. Номера строк с нуля.
byid={r[8]:r for r in pub if r[10]}
def journal(num,k,t,title=''):
    r=byid[str(num)]
    add(f'm{num}_{k}',r[0],title,int(r[3]),t,r[5],'magazines',r[10])

cuts={
24902:[13,33,39,57,73,93,122,144,156,168,195,220,238,260,273,296,315,329],
14293:[5,24,55,72,129,132,261,386],
116145:[11,52,60,71,89,97,108,116,126,136,167,188,241,309,334,368,389,431,458,480,563]}
for num,starts in cuts.items():
    lines=mag(byid[str(num)]).splitlines()
    for a,b in zip(starts,starts[1:]):
        if (num,a) in [(24902,33),(14293,129),(116145,188),(116145,309),(116145,368)]:continue
        title=lines[a].strip()
        body=lines[a+1:b]
        if num==116145:
            body=[l for l in body if not re.search(r'19\d\d|^Н\. Горбаневской',l)]
        if num==24902 and a==238:body=body[3:]
        if num==14293:
            body=[l for l in body if l.strip() not in ('Франсуа Федье','Александру Вустину')]
        journal(num,a,'\n'.join(body),'' if '*' in title else title)
journal(1038,1,'\n'.join(mag(byid['1038']).splitlines()[9:252]),'Памяти поэта')
journal(58570,1,mag(byid['58570']).split('1993, №')[0],'Прощание')

# Берём проверенные разделители. Вступления перед первым маркером пропускаем.
ids=[100975,110748,100044,34154,24988,90179,35463,29563,34200,24527,36576,46438,
18119,25822,89535,50963,4439,78645,59814,4832,4459,4614,4903,2673,16736,34203,42756,4433,107194,122184,2845,73129,63205,122125,11376]
for num in ids:
    t=mag(byid[str(num)])
    parts=re.split(r'\*\s*\*\s*\*',re.sub('<!--.*?-->','',t,flags=re.S))
    if num==24988:journal(num,0,parts[0].split('ДОСЛУШАЙТЕ!')[1],'Дослушайте!')
    if num==25822:journal(num,0,parts[0])
    for k,p in enumerate(parts[1:],1):
        if (num,k) in [(4832,27),(34154,7)]:continue
        skip={107194:[1,4,5,10,17],122184:[4],2845:[2,4],73129:[2,4],122125:[1,5],11376:[1,3,4],42756:[4],59814:[5,19],110748:[5,6,8],90179:[1],46438:[2]}
        if k in skip.get(num,[]):continue
        if num==4439 and k in [1,5]:
            title='Из фотоальбома' if k==1 else 'Седьмое Ноября'
            p,second=p.split(title)
            journal(num,str(k)+'b',second.replace('Данским.*','Данским.'),title)

        p=re.sub(r'(?m)^\s*(Я\. Гордину|Е\. Кушнеру|Джону Малмстаду|Ю\.К\.)\s*$','',p)
        journal(num,k,p)

# Дополнительные фрагменты с проверенными границами
extra={4907:[2,3,4,5,7,8,9,10,11],4747:[2,3,5,7,8,10,12,13],
       2531:[2,3,5,6,8,10,11],103992:[1,3,4,5,6,7,8,9],47331:[1,4,5,7,8]}
for num,indices in extra.items():
    text=re.sub('<!--.*?-->','',mag(byid[str(num)]),flags=re.S)
    blocks=re.split(r'\*\s*\*\s*\*',text)
    for k in indices:
        journal(num,k,blocks[k])

# Стихи.ру. Вне реестра остаются циклы, переводы, проза и спорные жанры.
allowed=set('без рубрики|любовная лирика|философская лирика|пейзажная лирика|городская лирика|гражданская лирика|религиозная лирика|стихи для детей|верлибр|белый и вольный стих|мистика и эзотерика|сонеты|акростихи|иронические стихи|шуточные стихи|сатирические стихи'.split('|'))
source=[];known=set()
from concurrent.futures import ThreadPoolExecutor
# Параллельное чтение мелких файлов сокращает ожидание в Windows.
with ThreadPoolExecutor(8) as pool:
    contents=dict(zip([r[1] for r in rows],pool.map(read,[st/'texts'/(r[1]+'.txt') for r in rows])))
for r in rows:
    uid='s'+r[1]
    if uid in known:
        rejected.append([uid,'повтор метаданных']);continue
    known.add(uid)
    try:
        date=datetime.strptime(r[10],'%d.%m.%Y')
        how='метаданные'
    except ValueError:
        date=datetime.strptime('/'.join(r[13].split('/')[3:6]),'%Y/%m/%d')
        how='ссылка и id'
    assert r[1].startswith(date.strftime('%Y%m%d'))
    source.append([uid,r[6],r[4],date.date(),how,r[13]])
    if r[4] not in allowed:
        rejected.append([uid,'рубрика '+r[4]]);continue
    add(uid,r[6],r[2],date.year,contents[r[1]],r[13],'stihi_ru',r[1]+'.txt')
for p in (st/'texts').glob('*.txt'):
    if 's'+p.stem not in known:rejected.append(['s'+p.stem,'нет метаданных'])
header='id author title year text source_url corpus'
save(out/'candidates.csv',header,records)
save('results/line_breaks.csv','id file lines longest_line status',audit)
save('results/exclusions.csv','id reason',rejected)
save('results/stihi_sources.csv','id author rubric date date_source source_url',source)
groups=['magazines','stihi_ru']
counts=[C(r[3] for r in records if r[-1]==g) for g in groups]
common=sorted(set(counts[0])&set(counts[1]))
years=sorted(set(counts[0])|set(counts[1]))
accepted=set(seen.values())
for col,label in [(1,'authors'),(2,'rubrics')]:
    save('results/stihi_'+label+'.csv','name sources candidates',[[v,n,sum(x[0] in accepted for x in source if x[col]==v)] for v,n in C(x[col] for x in source).most_common()])
def sample(random_state=42):
    rng=random.Random(random_state)
    test=[]
    for year in common:
        for group in groups:
            pool=sorted(r[0] for r in records if r[-1]==group and r[3]==year)
            test.extend(rng.sample(pool,1))
    return test
assert sample()==sample(42) and len(set(sample()))==2*len(common)
save('results/test_sample.csv','id',[[x] for x in sample()])
print(counts,common)
print(C(r[1] for r in records if r[-1]=='magazines'))
print(C((a[0][0],a[-1]) for a in audit),len(records),len(rejected))
print(min(x[3] for x in source),max(x[3] for x in source))
print([x for x in rejected if x[0].startswith('m')])

assert len(records)==len(set(r[0] for r in records))==len(seen)
assert all(r[1] and r[4] and r[5].startswith('http') for r in records)
ok={a[0] for a in audit if a[-1]=='нет явных признаков'}
def stats(items):
    return [len(items),sum(r[0] in ok for r in items)]
report=[]
for g in groups:
    subset=[r for r in records if r[-1]==g]
    period=[r for r in subset if r[3] in common]
    print(g,stats(subset),stats(period),len(set(r[1] for r in subset)),len(set(r[1] for r in period)))
    for author in sorted(set(r[1] for r in subset)):
        report.append([g,author,*stats([r for r in subset if r[1]==author]),*stats([r for r in period if r[1]==author])])
save('results/readiness.csv','corpus author total no_loss_flag common common_no_loss_flag',report)
save('results/years.csv','year magazines stihi_ru magazines_no_loss_flag stihi_ru_no_loss_flag',[[y,counts[0][y],counts[1][y],*[sum(r[0] in ok and r[3]==y and r[-1]==g for r in records) for g in groups]] for y in years])
used=C(a[1] for a in audit if a[0].startswith('m'))
save('results/publication_review.csv','author title year url file candidates status',[[r[0],r[1],r[3],r[5],r[10],used[r[10]],'частично разобрано' if r[10] in used else 'отложено' if r[10] else r[7]] for r in pub])
print('publications',len(used))

