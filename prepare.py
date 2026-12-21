"""Воспроизводимая подготовка Online Retail из официального ZIP UCI."""
from zipfile import ZipFile
from io import BytesIO
from datetime import datetime, timedelta
from collections import defaultdict, Counter
import csv
import xml.etree.ElementTree as ET
import sys

def extract(path):
    """Чтение Excel без сторонних зависимостей. Сохраняем номер чека."""
    with ZipFile(path) as archive:
        z = ZipFile(BytesIO(archive.read('Online Retail.xlsx')))
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    strings = [''.join(s.itertext()) for s in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    bills = defaultdict(Counter)
    names = Counter()
    for _, row in ET.iterparse(z.open('xl/worksheets/sheet1.xml')):
        if row.tag != ns+'row':
            continue
        d = {}
        for cell in row:
            v = cell.findtext(ns+'v')
            if v:
                d[cell.get('r')[0]] = strings[int(v)] if cell.get('t')=='s' else v
        row.clear()
        if not set('ABCDEFG') <= d.keys() or not d['G'].isdigit():
            continue
        code = d['B']
        if not code[:5].isdigit() or d['A'].startswith('C'):
            continue
        qty, price = int(float(d['D'])), float(d['F'])
        if qty <= 0 or price <= 0:
            continue
        date = datetime(1899,12,30)+timedelta(minutes=round(float(d['E'])*1440))
        bills[d['G'],date.isoformat(),d['A']][code] += round(100*price*qty)
        names[code,d['C']] += 1
    print(len(bills),len(set(k[0] for k in bills)))
    with open('raw.csv','w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        for (c,t,b),items in sorted(bills.items()):
            w.writerow([c,t,b,' '.join(sorted(items)),sum(items.values())])
    with open('names.csv','w',newline='',encoding='utf8') as f:
        csv.writer(f).writerows((x,n,k) for (x,n),k in names.most_common())

if __name__ == '__main__':
    extract(sys.argv[1])


def sample():
    """Первые десять чеков постоянных покупателей, словарь по первым восьми."""
    groups = defaultdict(list)
    for c,t,b,x,v in csv.reader(open('raw.csv',encoding='utf8')):
        groups[c].append((t,b,x.split(),v))
    groups = {c:r[:10] for c,r in groups.items() if len(r)>=10}
    freq = Counter(x for r in groups.values() for _,_,xs,_ in r[:8] for x in xs)
    keep = {x for x,_ in freq.most_common(10)}
    names = {}
    for x,n,_ in csv.reader(open('names.csv',encoding='utf8')):
        names.setdefault(x,n)
    print(len(groups),[(x,names[x]) for x in sorted(keep)])
    with open('retail.csv','w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['client_id','date','items','invoice','pence'])
        for i,r in enumerate(groups.values()):
            for j,(t,b,xs,v) in enumerate(r):
                w.writerow([i,t,' '.join(sorted(set(xs)&keep)),j,v])
    with open('products.csv','w',encoding='utf8',newline='') as f:
        csv.writer(f).writerows((x,names[x]) for x in sorted(keep))

if __name__ == '__main__':
    sample()


