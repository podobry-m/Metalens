import csv,json,math,hashlib
from pathlib import Path
run=Path(__file__).resolve().parent
src=run.parent/'period-sweep-aSiCH'
report=next((run.parent.parent/'reports').glob('*/*фазовому*.md'))
def checkmark(prefix):
    s=report.read_bytes()
    old=('- [ ] '+prefix).encode()
    checked=('- [x] '+prefix).encode()
    assert s.count(old)+s.count(checked)==1
    if old in s:
        report.write_bytes(s.replace(old,checked,1))
p=json.loads((src/'protocol.json').read_text())
rows=[(int(r['period_nm']),int(r['diameter_nm']),int(r['height_nm']),float(r['phase_deg']),float(r['transmission'])) for r in csv.DictReader((src/'library.csv').open())]
periods=[300,350,400,450]
pairs={(a,b) for a,b,*_ in rows}
assert len(rows)==len(pairs)==135
assert sorted({r[0] for r in rows})==periods
assert pairs=={(int(a),b) for a,ds in p['diameters_nm'].items() for b in ds}
assert all(h==530 and 0<=ph<360 and 0<=t<=1 for _,_,h,ph,t in rows)
expected=dict(periods_nm=periods,height_nm=530,wavelength_nm=635,source='Normal incidence, +z, x-polarized plane wave',phase='Phase of the area-averaged transmitted Ex relative to bare glass',monitor_z_nm=1030)
actual={k:p[k] for k in expected}
assert actual==expected
expected.update(unique_pairs=135,phase_range_deg='[0,360)',transmission_range='[0,1]')
actual.update(unique_pairs=len(pairs),phase_extrema_deg=[min(r[3] for r in rows),max(r[3] for r in rows)],transmission_extrema=[min(r[4] for r in rows),max(r[4] for r in rows)])
f=10000*math.sqrt(1-.7**2)/.7
protocol=dict(expected=expected, actual=actual, focal_length_nm=f, aperture_radius_nm=10000, phase_offset_rad=0, input_sha256={n:hashlib.sha256((src/n).read_bytes()).hexdigest() for n in ('library.csv','protocol.json')})
(run/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
checkmark('Сверить данные')
counts={}
for a in periods:
    candidates=sorted(r for r in rows if r[0]==a)
    n=10000//a
    points={(i*a,j*a) for i in range(-n,n+1) for j in range(-n,n+1) if a*a*(i*i+j*j)<=10000**2}
    path=run/f'layout-{a}.csv'
    columns='x_nm y_nm diameter_nm phase_deg target_phase_rad transmission score'.split()
    with path.open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(columns)
        for x,y in sorted(points):
            target=-math.tau/635*(math.sqrt(f*f+x*x+y*y)-f)
            def score(r):
                return math.sqrt(r[4])*math.cos(math.radians(r[3])-target)
            best=max(candidates,key=score)
            writer.writerow([x,y,best[1],best[3],target,best[4],score(best)])
    with path.open(newline='') as stream:
        result=list(csv.DictReader(stream))
    assert len(result)==len(points)
    assert {(int(r['x_nm']),int(r['y_nm'])) for r in result}==points
    for r in result:
        target=float(r['target_phase_rad'])
        scores={c[1]:math.sqrt(c[4])*math.cos(math.radians(c[3])-target) for c in candidates}
        top=max(scores.values())
        assert float(r['score'])==top and int(r['diameter_nm'])==min(d for d,s in scores.items() if s==top)
    counts[a]=len(result)
protocol['layout_counts']=counts
(run/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
checkmark('Сохранить четыре раскладки')
print(counts)
