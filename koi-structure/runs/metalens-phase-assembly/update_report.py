import csv, os, re
from pathlib import Path

root=Path(__file__).resolve().parent
fdtd=root/'fdtd'/('quarter-wide' if os.environ.get('METALENS_WIDE') == '1' else 'quarter')
report=next((root.parent.parent/'reports').glob('*/*фазовому*.md'))
with (fdtd/'summary.csv').open(newline='') as stream:
    rows=list(csv.DictReader(stream))
assert [int(r['period_nm']) for r in rows]==[300,350,400,450]
path=f'../../runs/metalens-phase-assembly/fdtd/{fdtd.name}/'
out=[
    '### Таблица A. Фокусировка по полям FDTD',
    '',
    '| Период, нм | z*, мкм | η | Δz* (PML), мкм | Δη (PML) | Статус | Карты |',
    '| ---: | ---: | ---: | ---: | ---: | --- | --- |',
]
for r in rows:
    status='максимум на границе интервала' if r['status']=='boundary' else 'максимум внутри интервала'
    links=' · '.join(f"[{plane}]({path}{r[plane]})" for plane in ('xy','xz'))
    values=[f'{float(r[k]):.6g}' if r[k] else '—' for k in ('z_star_um','eta','dz_pml_um','deta_pml')]
    out.append('| '+' | '.join([r['period_nm'],*values,status,links])+' |')
out+=['','### Выводы','']
out.append('В основном расчёте наибольшая эффективность у периода 300 нм (55,98%). '
           'Ближайший вариант, 350 нм, показал 51,71%.')
out.append('Для 300 нм увеличенный отступ до PML дал 56,19% вместо 55,98% '
           'и сместил фокус на 0,08 мкм к линзе. Изменение эффективности на 0,21 процентного пункта '
           'сочли малым относительно ближайшего разрыва в 4,27 процентного пункта и остановили '
           'оставшиеся проверки PML. Устойчивость порядка по эффективности к положению PML '
           'для всех пар остаётся открытой.')
out+=['',f'[Протокол расчёта]({path}protocol.json) · [Журнал сходимости]({path}convergence.csv) · [Таблица CSV]({path}summary.csv)']
s=report.read_bytes()
sep=b'\r\n' if b'\r\n' in s else b'\n'
stage='### Таблица A. Фокусировка по полям FDTD'.encode()
if stage not in s:
    start='### Полный расчёт FDTD'.encode()
    assert s.count(start)==1
    s=s.rstrip()+sep*2+sep.join(line.encode() for line in out)+sep
s=re.sub(rb'^live_note:[^\r\n]*', 'live_note: Основные расчёты и карты готовы. Проверка PML завершена для 300 нм, остальные прогоны остановлены.'.encode(), s, count=1, flags=re.M)
report.write_bytes(s)
