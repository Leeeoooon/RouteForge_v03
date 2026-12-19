"""Read-only checks of a staged AC track directory, not game validation."""
import argparse
import configparser
import json
from pathlib import Path
import re

def inspect(folder):
    folder=Path(folder); errors=[]; warnings=[]; models=[]
    cfg=configparser.ConfigParser(interpolation=None)
    try:
        with (folder/'models.ini').open(encoding='utf-8-sig') as f:cfg.read_file(f)
        for section in cfg.sections():
            if not re.fullmatch(r'MODEL_\d+',section):continue
            name=cfg.get(section,'FILE',fallback='')
            if not name or Path(name).name!=name or any(c in name for c in '/\\:') or not name.lower().endswith('.kn5'):
                errors.append('Invalid model path: '+name);continue
            path=folder/name
            if not path.is_file() or not path.resolve().is_relative_to(folder.resolve()):
                errors.append('Missing or external model: '+name);continue
            with path.open('rb') as f: magic=f.read(6)
            if magic!=b'sc6969':errors.append('Unexpected KN5 header: '+name)
            models.append(dict(name=name,bytes=path.stat().st_size))
    except (OSError,ValueError,configparser.Error) as e:errors.append(str(e))
    if not models:errors.append('No models found')
    for name in ('data/surfaces.ini','ui/ui_track.json'):
        if not (folder/name).is_file():errors.append('Missing '+name)
    try:
        data=json.loads((folder/'ui/ui_track.json').read_text(encoding='utf-8-sig'))
        if not isinstance(data,dict) or not data.get('name'):errors.append('Invalid track UI metadata')
    except (OSError,ValueError) as e:errors.append(str(e))
    try:
        surfaces=configparser.ConfigParser(interpolation=None)
        with (folder/'data/surfaces.ini').open(encoding='utf-8-sig') as f:surfaces.read_file(f)
        if not any(surfaces.get(s,'KEY',fallback='').upper()=='ROAD' for s in surfaces.sections()):warnings.append('No ROAD surface key; check mesh naming')
    except (OSError,ValueError,configparser.Error) as e:errors.append(str(e))
    return dict(ok=not errors,models=models,errors=errors,warnings=warnings,game_validated=False)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path)
    result=inspect(p.parse_args().folder);print(json.dumps(result,indent=2));raise SystemExit(0 if result['ok'] else 1)
