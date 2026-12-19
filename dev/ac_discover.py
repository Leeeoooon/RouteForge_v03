"""Read-only discovery of Steam libraries and Assetto Corsa; no game launch."""
import argparse
import json
import os
from pathlib import Path
import re

def libraries(root):
    yield root
    for f in (root/'steamapps/libraryfolders.vdf',root/'config/libraryfolders.vdf'):
        if f.is_file():
            for value in re.findall(r'"path"\s*"([^"]+)"',f.read_text(encoding='utf-8-sig',errors='replace')):
                yield Path(value.replace('\\\\','\\'))

def discover(extra=()):
    roots=list(map(Path,extra))
    if os.name=='nt':
        import winreg
        for hive,key in [(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam'),(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\Valve\Steam')]:
            try:
                with winreg.OpenKey(hive,key) as k:
                    for name in ('SteamPath','InstallPath'):
                        try: roots.append(Path(winreg.QueryValueEx(k,name)[0]))
                        except OSError: pass
            except OSError: pass
    for key in ('ProgramFiles(x86)','ProgramFiles'):
        if os.environ.get(key): roots.append(Path(os.environ[key])/'Steam')
    seen=set(); results=[]
    for root in roots:
        for lib in libraries(root):
            lib=lib.resolve()
            if lib in seen: continue
            seen.add(lib)
            manifest=lib/'steamapps/appmanifest_244210.acf'
            folder='assettocorsa'
            if manifest.is_file():
                match=re.search(r'"installdir"\s*"([^"]+)"',manifest.read_text(encoding='utf-8-sig',errors='replace'))
                if match and Path(match[1]).name==match[1]: folder=match[1]
            game=lib/'steamapps/common'/folder
            if game.is_dir() or manifest.is_file():
                editors=[str(p) for p in (game/'sdk').rglob('ksEditor.exe')] if (game/'sdk').is_dir() else []
                results.append(dict(game=str(game),manifest=manifest.is_file(),executables=[str(game/n) for n in ('acs.exe','acs_x86.exe','AssettoCorsa.exe') if (game/n).is_file()],editors=editors,tracks=(game/'content/tracks').is_dir()))
    return dict(libraries=sorted(map(str,seen)),candidates=results,game_validated=False)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--steam',action='append',default=[])
    print(json.dumps(discover(p.parse_args().steam),indent=2))
