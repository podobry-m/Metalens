import csv, os, sys
from pathlib import Path
from itertools import combinations
import numpy as np
import h5py
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.interpolate import RegularGridInterpolator

wide = os.environ.get('METALENS_WIDE') == '1'
os.chdir(Path(__file__).resolve().parent/'fdtd'/('quarter-wide' if wide else 'quarter'))
periods=(300,350,400,450)
f=10*np.sqrt(1-.7**2)/.7
origin=1.03
radius=.61*.635/.7
raw={(p,c):Path(f'raw-{p}-{c}.h5') for p in periods for c in (('base','pml') if p == 300 else ('base',))}

def load(group):
    return [group[k+'_um'][:] for k in 'xyz'],group['E'][:],group['H'][:]

def samples(lo,hi):
    return np.linspace(lo*f,hi*f,int(round((hi-lo)*f/.005))+1)

def location(path, z):
    with h5py.File(path) as src:
        g=src['focus_volume']
        axes=[g[k+'_um'][:] for k in 'xyz']
        i=np.searchsorted(axes[0],0).clip(1,len(axes[0])-1)
        j=np.searchsorted(axes[1],0).clip(1,len(axes[1])-1)
        e=g['E'][i-1:i+1,j-1:j+1]
    absolute=z+origin
    # Monitor samples can be displaced from the requested limits by the Yee grid.
    absolute=np.clip(absolute,axes[2][0],axes[2][-1])
    positions=np.column_stack((np.zeros((len(z),2)),absolute))
    e=RegularGridInterpolator((axes[0][i-1:i+1],axes[1][j-1:j+1],axes[2]),e)(positions)
    peak=np.argmax(np.sum(abs(e)**2,axis=-1))
    return z[peak], peak in (0,len(z)-1)

rad=radius*np.sqrt((np.arange(256)+.5)/256)
angle=np.arange(512)*2*np.pi/512
disk=np.stack([rad[:,None]*np.cos(angle),rad[:,None]*np.sin(angle)],axis=-1)

z = samples(.25, 2) if wide else samples(.5, 1.5)
focus = {key: location(path, z) for key, path in raw.items()}
if not wide and any(edge for _, edge in focus.values()):
    print('Focus reached the search boundary. Rebuilding with the expanded interval.')
    sys.exit(42)
metrics={}
maps={}
for (p,c),path in raw.items():
    peak,edge=focus[p,c]
    suffix='' if c=='base' else '-'+c
    with h5py.File(f'reference{suffix}.h5') as ref:
        norm,pin=ref.attrs['mean_E2'],ref.attrs['power_W']
    with h5py.File(path) as src:
        vol=src['focus_volume']
        x,y,vz=(vol[k+'_um'][:] for k in 'xyz')
        actual=np.clip(peak+origin,vz[0],vz[-1])
        i=np.searchsorted(vz,actual).clip(1,len(vz)-1)
        w=(actual-vz[i-1])/(vz[i]-vz[i-1])
        e,h=[(1-w)*vol[k][:,:,i-1]+w*vol[k][:,:,i] for k in ('E','H')]
        (xz,exz,hxz)=load(src['xz'])
    ef=RegularGridInterpolator((x,y),e)(disk)
    hf=RegularGridInterpolator((x,y),h)(disk)
    flux=.5*np.real(ef[...,0]*hf[...,1].conj()-ef[...,1]*hf[...,0].conj())
    eta=flux.mean()*np.pi*(radius*1e-6)**2/pin
    assert np.isfinite(eta)
    metrics[p,c]=float(actual-origin),float(eta),edge
    with h5py.File(f'fields-{p}-{c}.h5','w') as dst:
        dst.attrs.update(origin_um=origin,z_star_um=actual-origin,eta=eta,
                         focus_on_boundary=edge,incident_power_W=pin,incident_mean_E2=norm)
        for name,axes,E,H in (('xy',(x,y,[actual]),e[:,:,None],h[:,:,None]),('xz',xz,exz,hxz)):
            g=dst.create_group(name)
            for k,a in zip('xyz',axes):
                g[k+'_um']=a
            g.create_dataset('E',data=E,compression='gzip')
            g.create_dataset('H',data=H,compression='gzip')
    if c=='base':
        maps[p,'xy']=(x,y,np.sum(abs(e)**2,axis=-1)/norm)
        maps[p,'xz']=(xz[0],xz[2]-origin,np.sum(abs(exz[:,0])**2,axis=-1)/norm)

for plane in ('xy','xz'):
    vmax=max(maps[p,plane][2].max() for p in periods)
    xlim=(max(maps[p,plane][0][0] for p in periods),min(maps[p,plane][0][-1] for p in periods))
    ylim=(max(maps[p,plane][1][0] for p in periods),min(maps[p,plane][1][-1] for p in periods))
    for p in periods:
        x,y,a=maps[p,plane]
        fig,ax=plt.subplots(figsize=(6,4.5),layout='constrained')
        im=ax.pcolormesh(x,y,a.T,shading='auto',vmin=0,vmax=vmax)
        ax.set(xlim=xlim,ylim=ylim,xlabel='x (µm)',ylabel=plane[1]+' (µm)',title=f'{p} nm')
        fig.colorbar(im,ax=ax,label='Normalized |E|²')
        fig.savefig(f'focus-{p}-{plane}.png',dpi=180)
        plt.close(fig)
with Path('summary.csv').open('w',newline='') as stream:
    writer=csv.writer(stream)
    writer.writerow('period_nm z_star_um eta dz_pml_um deta_pml status xy xz'.split())
    for p in periods:
        z0,e0,edge=metrics[p,'base']
        pml=metrics.get((p,'pml'))
        changes=(None,None)
        if pml is not None:
            zp,ep,pml_edge=pml
            changes=(zp-z0,ep-e0)
            edge=edge or pml_edge
        writer.writerow((p,z0,e0,*changes,'boundary' if edge else 'interior',f'focus-{p}-xy.png',f'focus-{p}-xz.png'))

unresolved=list(combinations(periods,2))
print('unresolved:',unresolved)
print('leader:',None)
