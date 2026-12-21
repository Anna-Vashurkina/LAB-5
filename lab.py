"""Анализ последовательностей. Поддержка хранится в числе клиентов."""
import csv
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from math import ceil
from time import perf_counter
from statistics import median
from prefixspan import PrefixSpan


def load(path):
    """Без invoice строки одного клиента с одной датой образуют один чек."""
    groups = defaultdict(set)
    totals = Counter()
    for r in csv.DictReader(open(path, encoding='utf-8-sig')):
        c = r['client_id']
        t = datetime.fromisoformat(r['date'])
        groups[c,t,r.get('invoice','')].update(r['items'].replace(',', ' ').split())
        totals[c] += int(r.get('pence',0))
    db = defaultdict(list)
    for (c,t,b),xs in sorted(groups.items()):
        db[c].append((t,frozenset(xs)))
    return db, totals


def support(db, pattern, max_gap=None):
    """Сохраняем ВСЕ допустимые окончания, чтобы не потерять поздние совпадения."""
    count = 0
    for history in db.values():
        ends = []
        for k,step in enumerate(pattern):
            ends = [i for i,(t,b) in enumerate(history) if b.issuperset(step)
                    and (not k or any(j<i and (max_gap is None or
                    (t-history[j][0]).total_seconds() <= 86400*max_gap) for j in ends))]
            if not ends:
                break
        count += bool(ends)
    return count


def levels(baskets, threshold):
    """Apriori для наборов. Идентификатор — клиент либо отдельный чек."""
    ids = defaultdict(set)
    owners = {}
    for i,(owner,b) in enumerate(baskets):
        owners[i] = owner
        for x in b:
            ids[x,].add(i)
    result = {}
    while ids:
        level = {x:v for x,v in ids.items() if len({owners[i] for i in v})>=threshold}
        result.update({x:len({owners[i] for i in v}) for x,v in level.items()})
        ids = {}
        for a,b in combinations(sorted(level),2):
            if a[:-1] == b[:-1]:
                key = a+b[-1:]
                if all(s in level for s in combinations(key,len(a))):
                    ids[key] = level[a]&level[b]
    return result


def events(db,threshold):
    """Частые наборы одного чека с поддержкой по уникальным клиентам."""
    return levels(((c,b) for c,h in db.items() for _,b in h),threshold)


def apriori_all(db,min_sup,max_gap=None):
    """AprioriAll с соединением по общим шагам и проверкой кандидатов."""
    threshold = ceil(len(db)*min_sup)
    level = {(x,):n for x,n in events(db,threshold).items()}
    # Индекс позиций каждого частого набора. Один клиент даёт один голос.
    positions = {}
    for step, in level:
        positions[step] = {c:idx for c,h in db.items()
                           if (idx:=[i for i,(_,b) in enumerate(h) if b.issuperset(step)])}
    ends = {p:positions[p[0]] for p in level}
    result = dict(level)
    while level:
        following = defaultdict(list)
        for q in level:
            following[q[:-1]].append(q[-1])
        new, next_ends = {}, {}
        for p in level:
            for step in following[p[1:]]:
                candidate = p+(step,)
                # При ограничении разрыва удаление внутреннего шага может
                # оставить слишком длинную паузу. Проверяем лишь концы.
                if max_gap is None and any(candidate[:i]+candidate[i+1:] not in level
                                            for i in range(1,len(p))):
                    continue
                matches = {}
                for c in ends[p].keys() & positions[step].keys():
                    last = ends[p][c]
                    valid = [i for i in positions[step][c] if any(
                        j<i and (max_gap is None or
                        (db[c][i][0]-db[c][j][0]).total_seconds()<=86400*max_gap)
                        for j in last)]
                    if valid:
                        matches[c] = valid
                n = len(matches)
                if n >= threshold:
                    new[candidate] = n
                    next_ends[candidate] = matches
        ends = next_ends
        result.update(new)
        level = new
    return result


def prefix(db,min_sup):
    """Библиотека принимает плоские списки. Разделитель требует смены чека."""
    threshold = ceil(len(db)*min_sup)
    alphabet = sorted(events(db,threshold))
    encoded = []
    for h in db.values():
        row = []
        for _,b in h:
            row.extend(x for x in alphabet if b.issuperset(x))
            row.append(())
        encoded.append(row)

    def bound(p,matches):
        """Разрешаем только чередование набора и границы чека."""
        return len(matches) if bool(p[-1]) == bool(len(p)%2) else 0

    found = PrefixSpan(encoded).frequent(threshold, key=lambda p,m:len(m),
                                        bound=bound, filter=lambda p,m:len(p)%2==1)
    return {tuple(p[::2]):n for n,p in found}


def verify():
    """Ручной эталон при 50 %. Совместный чек отличается от двух чеков."""
    db,_ = load('toy.csv')
    a,b,ab = ('A',),('B',),('A','B')
    expected = {(a,):4,(b,):4,(ab,):2,(a,b):3,(b,b):2,(ab,b):2}
    assert apriori_all(db,.5) == prefix(db,.5) == expected
    assert (a,b) not in apriori_all(db,.5,7)
    print('toy OK')


def label(p):
    return ' > '.join('+'.join(x) for x in p)


def save(name,header,rows):
    with open(name+'.csv','w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        w.writerow(header.split())
        w.writerows(rows)


def associations(db):
    """Все правила между одиночными товарами, частыми вместе в 1 % чеков."""
    bags = [b for h in db.values() for _,b in h]
    f = levels(enumerate(bags),ceil(.01*len(bags)))
    ranking = []
    for pair,n in f.items():
        if len(pair)==2:
            x,y = pair
            for a,b in [(x,y),(y,x)]:
                lift = n*len(bags)/(f[a,]*f[b,])
                ranking.append((lift,n/f[a,],a,b,n))
    rows = []
    for lift,conf,a,b,n in sorted(ranking,reverse=True)[:3]:
        k = support(db,((a,),(b,)))
        rows.append((a,b,n,round(conf,5),round(lift,5),k,k/len(db)))
    save('rules','X Y bills confidence lift clients seq_support',rows)
    print(rows)


def predict(db):
    """Контекст предпоследнего чека, цель — последний. Пустые чеки сохраняем."""
    train = {c:h[:int(.8*len(h))] for c,h in db.items()}
    freq = Counter(x for h in train.values() for _,b in h for x in b)
    popular = min(freq,key=lambda x:(-freq[x],x))
    patterns = apriori_all(train,.05)
    rules = sorted((-n,x,y[0]) for (x,y),n in
                   [(p,k) for p,k in patterns.items() if len(p)==2 and len(p[1])==1])
    rows = []
    for c,h in db.items():
        context,actual = h[-2][1],h[-1][1]
        choice = next((y for _,x,y in rules if context.issuperset(x)),None)
        rows.append((c,choice or popular,int(choice is not None),
                     int((choice or popular) in actual),int(popular in actual)))
    save('predictions','client_id prediction matched hit baseline_hit',rows)
    print('recommend',popular,len(rules),len(rows),[sum(r[i] for r in rows) for i in (2,3,4)])


def contrast(db,totals):
    """Порог выручки по линейно интерполированному квартилю, в пенсах."""
    values = sorted(totals.values())
    pos = .75*(len(values)-1)
    i = int(pos)
    q = values[i]+(pos-i)*(values[i+1]-values[i])
    high = {c:h for c,h in db.items() if totals[c]>=q}
    low = {c:h for c,h in db.items() if c not in high}
    fh,fl = apriori_all(high,.05),apriori_all(low,.05)
    rows = []
    for p in sorted(fh.keys()|fl.keys()):
        a,b = support(high,p)/len(high),support(low,p)/len(low)
        rows.append((a-b,label(p),a,b,len(p)))
    rows.sort(reverse=True)
    save('contrast','difference pattern high low steps',rows)
    best = [r for r in rows if r[-1]>=2 and r[0]>0][:5]
    print('groups',q,len(high),len(low),len(fh),len(fl),best)
    return best


def run():
    verify()
    db,totals = load('retail.csv')
    timing = []
    for s in (.05,.10,.20):
        results = []
        for func in (apriori_all,prefix):
            durations = []
            for _ in range(3):
                start = perf_counter()
                found = func(db,s)
                durations.append(perf_counter()-start)
            results.append(found)
            timing.append((func.__name__,s,round(median(durations),6),len(found),
                           sum(len(p)>1 for p in found)))
        assert results[0] == results[1]
        if s==.05:
            full = results[0]
    print(timing)
    save('timing','algorithm min_sup seconds patterns multistep',timing)
    short = apriori_all(db,.05,7)
    assert short.keys() <= full.keys()
    ordered = sorted(full,key=lambda p:(-full[p],p))
    assert all(support(db,p)==full[p] for p in full)
    save('patterns','pattern clients clients_7d',
         [(label(p),full[p],support(db,p,7)) for p in ordered])
    print('gap',len(short),[(label(p),full[p],support(db,p,7)) for p in ordered if len(p)>1][:10])
    associations(db)
    predict(db)
    best = contrast(db,totals)
    return timing,full,best


if __name__ == '__main__':
    run()

