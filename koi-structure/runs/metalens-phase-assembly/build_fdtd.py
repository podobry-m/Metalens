import csv, json, os
from pathlib import Path
import numpy as np
import lumapi

root = Path(__file__).resolve().parent
wide = os.environ.get('METALENS_WIDE') == '1'
output = root/'fdtd'/('quarter-wide' if wide else 'quarter')
output.mkdir(exist_ok=True)
os.chdir(output)
focus_min, focus_max = (0.25, 2.0) if wide else (0.5, 1.5)
f_um = 10*np.sqrt(1-.7**2)/.7
z_start_um = 1.03 + focus_min*f_um
z_stop_um = 1.03 + focus_max*f_um
boundaries = {'x min': 'Anti-Symmetric', 'y min': 'Symmetric',
              'x max': 'PML', 'y max': 'PML', 'z min': 'PML', 'z max': 'PML'}
lib = json.loads((root.parent/'period-sweep-aSiCH/protocol.json').read_text())
cases = {'base': (1.5, 1), 'pml': (2.5, 1)}
glass = lib['substrate_material']
protocol = dict(version='2025 R2 (v252)', materials=[lib['material_db'],glass],
                wavelength_nm=635, source=dict(type='import E only', polarization='x',
                diameter_um=20, dz_um=-0.5, direction='+z', sample_um=0.05),
                cases={k:dict(padding_um=v[0],mesh_accuracy=v[1]) for k,v in cases.items()},
                max_time_fs=1000, auto_shutoff_min=1e-6, boundary=boundaries, focus_search_f=[focus_min, focus_max],
                focus_monitor_z_um=[z_start_um, z_stop_um], origin_um=1.03,
                reference='Same source and region in homogeneous glass, monitor at z=0',
                pillar_geometry='Assembly Group with x, y and radius mapping',
                command='python build_fdtd.py')
Path('protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')

def model(s, period, case):
    s.newproject()
    pad, accuracy = cases[case]
    lateral = (10.25+pad)*1e-6
    low, high = (-0.5-pad)*1e-6, (z_stop_um+pad)*1e-6
    s.addfdtd(**{'dimension':'3D','x':0,'y':0,'x span':2*lateral,'y span':2*lateral,
               'z min':low,'z max':high,'mesh accuracy':accuracy,
               'simulation time':1e-12,'auto shutoff min':1e-6})
    for face, condition in boundaries.items():
        s.set(f'{face} bc', condition)
    for face, condition in boundaries.items():
        assert s.get(f'{face} bc').lower() == condition.lower()
    s.addrect(name='glass',material=glass,x=0,y=0,**{
        'x span':2*lateral+2e-6,'y span':2*lateral+2e-6,'z min':low-1e-6,
        'z max':0 if period else high+1e-6})
    if period:
        s.importmaterialdb(lib['material_db'])
        with (root/f'layout-{period}.csv').open(newline='') as inp:
            pillars=np.array([[float(r[k])*1e-9 for k in ('x_nm','y_nm','diameter_nm')]
                              for r in csv.DictReader(inp)])
        by_center = {(x, y): diameter for x, y, diameter in pillars}
        assert len(by_center) == len(pillars)
        for (x, y), diameter in by_center.items():
            assert by_center[-x, y] == by_center[x, -y] == diameter
        mapping = pillars.T.copy()
        mapping[2] /= 2
        s.putv('pillar_mapping', mapping)
        s.eval('''
addassemblygroup({"name": "pillars"});
addcircle;
set("name", "pillar");
set("material", "aSiCH");
set("z min", 0);
set("z max", 530e-9);
addtogroup("::model::pillars");
setnamed("::model::pillars", "parameters", {"x", "y", "radius"});
setnamed("::model::pillars", "mapping", pillar_mapping);
''')
        readback = s.getnamed('::model::pillars', 'mapping')
        np.testing.assert_allclose(readback, mapping, rtol=0, atol=1e-15)
    x=np.arange(-210,211)*50e-9
    s.putv('sx',x)
    s.putv('sy',x)
    ex=((x[:,None]**2+x[None,:]**2)<=1e-10).astype(float)
    s.putv('ex',ex)
    s.eval('''
src=rectilineardataset("aperture",sx,sy,0);
src.addattribute("E",ex,0*ex,0*ex);
addimportedsource;
set("name","aperture");
set("injection axis","z-axis");
set("direction","forward");
set("wavelength start",635e-9);
set("wavelength stop",635e-9);
importdataset(src);
set("z",-500e-9);
''')
    s.setglobalmonitor('frequency points',1)
    if period:
        s.adddftmonitor(name='xz',**{'monitor type':'2D Y-normal','y':0,'x':0,'x span':8e-6,
                                     'z min':z_start_um*1e-6,
                                     'z max':z_stop_um*1e-6,'output Hx':1,'output Hy':1,'output Hz':1})
        # Keep a narrow volume around the focal axis for extraction of xy at the measured focus.
        s.adddftmonitor(name='focus_volume',**{'monitor type':'3D','x':0,'y':0,
                       'x span':5e-6,'y span':5e-6,'z min':z_start_um*1e-6,
                       'z max':z_stop_um*1e-6,'output Hx':1,'output Hy':1,'output Hz':1})
    else:
        s.adddftmonitor(name='incident',**{'monitor type':'2D Z-normal','z':0,'x':0,'y':0,
                        'x span':20.2e-6,'y span':20.2e-6,'output Hx':1,'output Hy':1,'output Hz':1})
    name = f'lens-{period}' if period else 'reference'
    if case!='base':
        name+=f'-{case}'
    s.save(str(Path(name+'.fsp').resolve()))
    print(f'Saved {name}',flush=True)

with lumapi.FDTD(hide=True) as s:
    for case in cases:
        for period in (300,350,400,450,None):
            model(s,period,case)
