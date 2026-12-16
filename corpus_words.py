"""Подготовка текста и подсчёт слов без изменения авторского написания."""
import re

PARTS = {'m116145_480': ('I', 'II', 'III'), 'm116145_241': ('1', '2')}
WORD = re.compile(r'[^\W\d_]+(?:[-‑][^\W\d_]+)*')


def tokens(row):
    labels = PARTS.get(row['id'], ())
    return [word for line in row['text'].splitlines() if line.strip() not in labels
            for word in WORD.findall(line)]


def words(row):
    return len(tokens(row))


def prepare(rows, epigraphs):
    changes = []
    for row in rows:
        key, body = row['id'], row['text']
        if key in epigraphs:
            prefix, sep, rest = body.partition('\n\n')
            if not sep or not rest or not prefix.endswith(epigraphs[key]):
                raise ValueError(key)
            row['text'] = rest
            note = 'Снят эпиграф с подписью ' + epigraphs[key]
        elif key in PARTS:
            labels = PARTS[key]
            if tuple(s.strip() for s in body.splitlines() if s.strip() in labels) != labels:
                raise ValueError(key)
            note = 'При токенизации пропущены строки ' + ', '.join(labels)
        elif key == 'm107194_11':
            note = '«нашемелкобесье» совпадает с публикацией, оставлено слитно'
        else:
            continue
        changes.append([key, len(WORD.findall(body)), words(row), note, row['source_url']])
    return changes
