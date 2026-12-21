"""Векторные диаграммы из результатов экспериментов, без внешних зависимостей."""
import csv
from pathlib import Path


def read(name):
    with open(name+'.csv',encoding='utf8') as f:
        return list(csv.DictReader(f))


def text(x,y,value,size=17,anchor='start',color='#173853'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-family="Arial,sans-serif" font-size="{size}">{value}</text>'


def write(name,title,content,h):
    data = f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{h}" viewBox="0 0 880 {h}"><rect width="100%" height="100%" fill="white"/>'
    Path(name+'.svg').write_text(data+text(26,35,title,23)+content+'</svg>',encoding='utf8')


def charts():
    rows = read('timing')[::2]
    s = ''
    for i,r in enumerate(rows):
        y = 65+i*52
        width = 670*int(r['patterns'])/max(int(z['patterns']) for z in rows)
        s += text(30,y+19,f"{float(r['min_sup']):.0%}")
        s += f'<rect x="95" y="{y}" width="{width}" height="26" fill="#087971"/>'
        s += text(105+width,y+19,r['patterns'])
    write('support','Число шаблонов при разных порогах поддержки',s,222)

    r = next(z for z in read('patterns') if z['pattern']=='20725 > 85099B')
    s = '<path d="M296 119 H568" stroke="#097971" stroke-width="5"/><path d="M560 107 L584 119 L560 131Z" fill="#097971"/>'
    for x,code,desc in [(20,'20725','Сумка для обеда'),(584,'85099B','Большая сумка')]:
        s += f'<rect x="{x}" y="73" width="276" height="90" rx="12" fill="#def2ee"/>'
        s += text(x+138,110,desc,20,'middle')+text(x+138,140,'Red Retrospot · '+code,16,'middle')
    s += text(440,96,r['clients']+' из 386 клиентов',18,'middle')
    s += text(440,154,'За 7 дней — '+r['clients_7d'],16,'middle')
    write('transition','Покупки одной серии в разных чеках',s,194)

    s = ''
    rows = [r for r in read('contrast') if int(r['steps'])>=2][:5]
    for i,r in enumerate(rows):
        y = 69+i*48
        width = float(r['difference'])*1750
        s += text(25,y+18,r['pattern'].replace(' > ',' → '))
        s += f'<rect x="305" y="{y}" width="{width}" height="25" fill="#17648b"/>'
        s += text(316+width,y+18,f"+{100*float(r['difference']):.2f} п.п.")
    write('difference','Разница поддержек • HighValue минус LowValue',s,316)


if __name__ == '__main__':
    charts()

