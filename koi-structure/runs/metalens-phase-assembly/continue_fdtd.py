import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
report = next((root.parent.parent/'reports').glob('*/*фазовому*.md'))
env = os.environ.copy()
env['APPDATA'] = str(root/'fdtd'/'runtime')

def checkmark(prefix):
    body = report.read_bytes()
    old = ('- [ ] '+prefix).encode()
    checked = ('- [x] '+prefix).encode()
    assert body.count(old)+body.count(checked) == 1
    if old in body:
        report.write_bytes(body.replace(old, checked, 1))

for wide in (False, True):
    env['METALENS_WIDE'] = str(int(wide))
    fdtd = root/'fdtd'/('quarter-wide' if wide else 'quarter')
    subprocess.run([sys.executable, '-u', str(root/'build_fdtd.py')], env=env, check=True)
    checkmark('Собрать в решателе')
    subprocess.run([sys.executable, '-u', str(root/'run_fdtd.py')], env=env, check=True)
    with (fdtd/'comparison.txt').open('w', encoding='utf-8') as out:
        analysis = subprocess.run([sys.executable, '-u', str(root/'analyze_fdtd.py')],
                                  env=env, stdout=out)
    if analysis.returncode == 42 and not wide:
        continue
    analysis.check_returncode()
    subprocess.run([sys.executable, '-u', str(root/'update_report.py')], env=env, check=True)
    break
