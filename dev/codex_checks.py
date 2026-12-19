"""Run checks with bounded console output; full logs stay local."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
def run(name,args,logdir,timeout=600):
    log=logdir/(name+'.log')
    start=time.monotonic()
    with log.open('wb') as f:
        try:
            code=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            code=124
        except OSError as e:
            f.write(str(e).encode());code=127
    with log.open('rb') as f:
        f.seek(max(0,log.stat().st_size-8192))
        tail=f.read().decode(errors='replace').splitlines()
    return dict(check=name,code=code,seconds=round(time.monotonic()-start,2),log=str(log.relative_to(ROOT)),tail=[s[:300] for s in tail[-(5 if code==0 else 20):]])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--full',action='store_true')
    p.add_argument('--test',action='append',default=[])
    a=p.parse_args()
    if not a.full and not a.test:p.error('Specify --full or --test MODULE')
    logs=ROOT/'outputs'/'codex_checks';logs.mkdir(parents=True,exist_ok=True)
    jobs=[]
    if a.test:jobs.append(('targeted',[sys.executable,'-m','unittest',*a.test]))
    if a.full:jobs.extend([('python',[sys.executable,'-m','unittest','discover']),('js',['node','dev/test_ui_consistency.js'])])
    results=[run(n,c,logs) for n,c in jobs]
    (logs/'summary.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps(results,ensure_ascii=True))
    return int(any(x['code'] for x in results))

if __name__=='__main__':sys.exit(main())
