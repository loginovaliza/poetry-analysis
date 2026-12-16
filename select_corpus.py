"""Сбор двух выборок. Запуск из корня проекта в Python 3.13."""
import csv, random, re, html, hashlib
from pathlib import Path
from collections import Counter, defaultdict
from statistics import mean

random_state = 42
folder = Path("data/clean")
results = Path("results")
periods = ['2000–2005','2006–2010','2011–2016']
groups = ['professional','amateur']
def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter=';'))

def save(path, columns, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(columns.split())
        w.writerows(rows)

def norm(s):
    return re.sub('[^а-яa-z0-9]', '', s.lower().replace('ё','е'))

def period(r):
    return int(r['year'] > '2005') + int(r['year'] > '2010')

from corpus_words import prepare, words

professional = dict.fromkeys('Сергей Гандлевский|Александр Кушнер|Борис Рыжий|Алексей Цветков|Бахыт Кенжеев|Тимур Кибиров|Мария Степанова|Виктор Кривулин|Елена Шварц'.split('|'),10)
professional['Ольга Седакова'] = 7
data = sorted(read(folder/'candidates.csv'), key=lambda r:r['id'])
flags = {r['id']:r for r in read(results/'line_breaks.csv')}
pub = {r['Извлечённый файл']:r for r in read(results/'publications.csv') if r['Извлечённый файл']}
sources = {r['id']:r for r in read(results/'stihi_sources.csv')}
pool = defaultdict(lambda:[[],[],[]])
excluded = {}
# Исключения после сверки, до замены. Состав авторов и квоты сохраняем.
manual = {
    'm2673_1':'посвящение слито с первой строкой',
    'm34200_9':'посвящение слито с первой строкой',
    'm116145_126':'неясная граница последнего слова, возможен авторский обрыв',
}
seen = {}
for r in data:
    if not '2000' <= r['year'] <= '2016':
        continue
    i, a, t = r['id'],r['author'],r['text']
    if r['corpus']=='magazines':
        p = pub[flags[i]['file']]
        assert (a,r['year'],r['source_url']) == (p['Автор'],p['Год'],p['Ссылка'])
        assert a in professional and i.split('_')[0]=='m'+p['textid']
    else:
        p = sources[i]
        assert (a,r['year'],r['source_url']) == (p['author'],p['date'][:4],p['source_url'])
        assert a not in professional
    error = None
    if re.search(r'[а-яё][А-ЯЁ]|[а-яё][A-Za-z]|[A-Za-z][а-яё]|[┬�]|[<>]|https?://|об авторе|прим\. ред|публикация |[а-яё][!?,;:][А-Яа-яЁё]',t):
        error='подозрительное соединение, символ или вставка'
    if norm(t) in seen:
        error='дубликат '+seen[norm(t)]
    if error:
        excluded[i]=error
    else:
        pool[a][period(r)].append(r)
        seen[norm(t)]=i

# Минимум и максимум для каждого периода при заданной квоте автора.
def bounds(a,q):
    sizes = list(map(len,pool[a]))
    total = sum(sizes)
    if total < q:
        raise ValueError(f'{a}: доступно {total}, нужно {q}')
    return [max(0,q-total+n) for n in sizes]+[min(n,q) for n in sizes]

def limits(quota):
    return [sum(col) for col in zip(*(bounds(a,q) for a,q in quota.items()))]

def options(b):
    return [(x,y,97-x-y) for x in range(b[0],b[3]+1)
            for y in range(b[1],b[4]+1) if b[2]<=97-x-y<=b[5]]

# Для трёх периодов достаточно ограничений по каждому и общей суммы.
def distance(goal,b):
    return max([0]+[max(b[j]-n,n-b[j+3]) for j,n in enumerate(goal)])

rng = random.Random(random_state)
available = sorted(a for a in pool if a not in professional and sum(map(len,pool[a]))>=7)
ten = [a for a in available if sum(map(len,pool[a]))>=10]
goals = options(limits(professional))
rng.shuffle(goals)
best = 100
min_early = min(x[0] for x in goals)
for trial in range(100000):
    names = rng.sample(ten,9)
    q = dict.fromkeys(names,10)
    q[rng.choice([a for a in available if a not in q])] = 7
    if min_early-sum(min(len(pool[a][0]),n) for a,n in q.items())>=best:
        continue
    b = limits(q)
    # Отсекаем варианты, которые заведомо не улучшат совпадение.
    if min_early-b[3]>=best:
        continue
    goal = min(goals,key=lambda x:distance(x,b))
    score = distance(goal,b)
    if score<best:
        best,amateur,target = score,q,goal
    if not best:
        break
other = min(options(limits(amateur)),key=lambda x:sum(abs(a-b) for a,b in zip(target,x)))

def select(quota,target):
    left = list(target)
    chosen = []
    rest = quota.copy()
    for a,q in quota.items():
        del rest[a]
        b = limits(rest) if rest else [0]*6
        possible = []
        for x in range(q+1):
            for y in range(q-x+1):
                take = [x,y,q-x-y]
                if all(n<=len(pool[a][j]) and b[j]<=left[j]-n<=b[j+3] for j,n in enumerate(take)):
                    possible.append(take)
        take = rng.choice(possible)
        for j,n in enumerate(take):
            # Независимая очередь автора и периода, порядок не зависит от строк CSV.
            queue = sorted(pool[a][j],key=lambda r:hashlib.sha256(f"{random_state}:{r['id']}".encode()).digest())
            valid=[r for r in queue if r['id'] not in manual]
            if len(valid)<n:
                raise ValueError(f'Нет замены для {a}, {periods[j]}')
            skipped=[r for r in queue[:n] if r['id'] in manual]
            replacements.extend((old['id'],new['id'],a,periods[j],manual[old['id']])
                                for old,new in zip(skipped,valid[n-len(skipped):n]))
            chosen.extend(valid[:n])
            left[j]-=n
    assert Counter(r['author'] for r in chosen)==quota and not any(left)
    return chosen

replacements=[]
sets = [select(professional,target),select(amateur,other)]
selected = sets[0]+sets[1]
print(trial,len(amateur),target,other,len(excluded))
assert len(set(norm(r['text']) for r in selected))==len(set(r['id'] for r in selected))==194

from concurrent.futures import ThreadPoolExecutor
def check(r):
    i=r['id']
    path=Path('data/raw')/('Magazines' if i.startswith('m') else 'stihi_ru')/'texts'/flags[i]['file']
    raw=path.read_text(encoding='utf-8-sig')
    raw=re.sub('<!--.*?-->','',html.unescape(raw),flags=re.S)
    return norm(r['text']) in norm(raw)
with ThreadPoolExecutor(6) as pool2:
    checked=list(pool2.map(check,selected))

assert all(checked), [r['id'] for r,ok in zip(selected,checked) if not ok]
assert all(norm(r['text']) not in norm(s['text']) for r in selected for s in selected if r!=s)
assert target==other
# Общий файл сохраняет обозначения источников из реестра.
cols='id author title year text source_url corpus'
save(folder/'corpus_original.csv',cols,[[r[c] for c in cols.split()] for r in selected])
import json
rules = json.loads(Path('data/private_rules.json').read_text(encoding='utf-8-sig'))
changes = prepare(selected, rules['epigraphs'])
save(results/'corpus_changes.csv','id words_before words_after decision source_url',changes)
for name,rows in zip(groups+['corpus'],sets+[selected]):
    save(folder/(name+'.csv'),cols,[[r[c] for c in cols.split()] for r in rows])

metadata=[]
table=[]
for r in selected:
    i=r['id']
    flag=flags[i]
    p=pub.get(flag['file'],{})
    ref=p.get('Журнал','Стихи.ру')
    item=[i,r['author'],r['title'],r['year'],periods[period(r)],r['corpus'],ref,
          r['source_url'],flag['file'],flag['status'],words(r),p.get('Страница автора',''),
          p.get('Старая ссылка',''),p.get('Название публикации','')]
    metadata.append(item)
    table.append(item+[r['text']])
meta='id author title year period corpus source source_url raw_file breaks words author_page old_url publication'
save(folder/'metadata.csv',meta,metadata)
save(folder/'review.csv',meta+' text',table)
save(results/'selection_replacements.csv','removed replacement author period reason',replacements)
save(results/'selection_exclusions.csv','id reason',sorted(excluded.items()))
stats=[]
for name,rows in zip(groups,sets):
    lengths=list(map(words,rows))
    stats.append([name,len(rows),len(set(r['author'] for r in rows)),sum(lengths),
                  round(mean(lengths),2),sum(flags[r['id']]['status']=='вероятна утрата' for r in rows)])
print(stats)
save(results/'selection_stats.csv','corpus texts authors words mean_words possible_line_loss',stats)
save(results/'selection_years.csv','year professional amateur',
     [[y]+[sum(int(r['year'])==y for r in rows) for rows in sets] for y in range(2000,2017)])
save(results/'selection_periods.csv','period professional amateur',zip(periods,target,other))
save(results/'selection_authors.csv','corpus author texts words early middle late',
     [[name,a,len(rs),sum(map(words,rs)),*[sum(period(r)==j for r in rs) for j in range(3)]]
      for name,rows in zip(groups,sets) for a in sorted(set(r['author'] for r in rows))
      for rs in [[r for r in rows if r['author']==a]]])

restored = folder/'professional_restored.csv'
if restored.exists():
    fixed = read(restored)
    if [(r['id'],r['text'].split()) for r in fixed] == [(r['id'],r['text'].split()) for r in sets[0]]:
        save(folder/'corpus_restored.csv',cols,[[r[c] for c in cols.split()] for r in fixed+sets[1]])
