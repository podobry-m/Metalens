import csv, os, re, time
from pathlib import Path
import h5py
import lumapi
import numpy as np
from scipy.interpolate import RegularGridInterpolator

root = Path(__file__).resolve().parent/'fdtd'/(
    'quarter-wide' if os.environ.get('METALENS_WIDE') == '1' else 'quarter')
os.chdir(root)
periods=(300,350,400,450)
case_periods={'base': periods, 'pml': (300,)}
f=10*np.sqrt(1-.7**2)/.7
origin=1.03
radius=.61*.635/.7

def fields(s, monitor):
    axes = [np.asarray(s.getdata(monitor, axis, 2)).ravel()*1e6 for axis in 'xyz']
    for axis in axes[:2]:
        if len(axis) > 1:
            np.testing.assert_allclose(axis, -axis[::-1], atol=1e-8, rtol=0)
    shape = tuple(map(len, axes))
    e, h = (np.stack([s.getdata(monitor, field+axis, 2).reshape(shape)
                      for axis in 'xyz'], axis=-1) for field in ('E', 'H'))
    return axes, e, h

def disk(axes, e, h, r):
    # Midpoint quadrature uniform in area, with interpolation on the monitor grid.
    rad=r*np.sqrt((np.arange(256)+.5)/256)
    angle=np.arange(512)*2*np.pi/512
    pts=np.stack([rad[:,None]*np.cos(angle),rad[:,None]*np.sin(angle)],axis=-1)
    ef=RegularGridInterpolator(axes,e)(pts)
    hf=RegularGridInterpolator(axes,h)(pts)
    sz=.5*np.real(ef[...,0]*hf[...,1].conj()-ef[...,1]*hf[...,0].conj())
    return sz.mean()*np.pi*(r*1e-6)**2, np.sum(abs(ef)**2,axis=-1).mean()

def solve(s,name):
    print(f'Running {name}',flush=True)
    folder=root
    s.load(str(folder/(name+'.fsp')))
    start=time.monotonic()
    s.run()
    logs=list(folder.glob(name+'_p*.log'))
    assert logs, f'{name}: missing engine log'
    log=max(logs,key=lambda x:x.stat().st_mtime).read_text(errors='replace')
    wall=re.search(r'Overall wall time measurements in seconds:\s*([\d.]+)',log)
    elapsed=float(wall[1]) if wall else time.monotonic()-start
    assert 'Simulation completed successfully' in log, f'{name}: simulation unsuccessful'
    statuses=re.findall(r'Auto Shutoff:\s*([\d.eE+-]+)',log,re.I)
    final=float(statuses[-1]) if statuses else None
    if re.search(r'auto\s*shutoff criteria (?:were |was |are |is )?(?:met|satisfied|reached)|simulation completed at auto shutoff',log,re.I):
        final=min(final or 1e-6,1e-6)
    with Path('convergence.csv').open('a',newline='') as stream:
        writer=csv.writer(stream)
        if stream.tell()==0:
            writer.writerow(('model','wall_s','final_reported_auto_shutoff','engine_log'))
        writer.writerow((name,elapsed,final,str(max(logs,key=lambda x:x.stat().st_mtime).relative_to(root))))
    if final is None or final>1e-6:
        raise RuntimeError(f'{name}: engine log does not confirm decay below 1e-6 (last value {final})')

def write_group(g, axes, e, h):
    for k,a in zip('xyz',axes):
        g[k+'_um']=a
    g.create_dataset('E',data=e,compression='gzip')
    g.create_dataset('H',data=h,compression='gzip')

with lumapi.FDTD(hide=True) as s:
    for case, selected_periods in case_periods.items():
        suffix='' if case=='base' else '-'+case
        name='reference'+suffix
        target=Path(name+'.h5')
        if not target.exists():
            solve(s,name)
            axes,e,h=fields(s,'incident')
            power,norm=disk(axes[:2],e[:,:,0],h[:,:,0],10)
            assert power>0 and norm>0
            with h5py.File(target.with_suffix('.tmp'),'w') as out:
                write_group(out,axes,e,h)
                out.attrs.update(power_W=power,mean_E2=norm)
            target.with_suffix('.tmp').replace(target)
        for period in selected_periods:
            name=f'lens-{period}'+suffix
            target=Path(f'raw-{period}-{case}.h5')
            if target.exists():
                continue
            solve(s,name)
            with h5py.File(target.with_suffix('.tmp'),'w') as out:
                for monitor in ('xz','focus_volume'):
                    write_group(out.create_group(monitor),*fields(s,monitor))
            target.with_suffix('.tmp').replace(target)
