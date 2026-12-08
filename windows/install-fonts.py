#!/usr/bin/env python3
"""Download accessibility fonts directly from their upstream repositories."""
import json, urllib.request, sys, argparse, time
from pathlib import Path
from urllib.parse import quote
parser=argparse.ArgumentParser(); parser.add_argument("--only", choices=["Google Sans Text","Google Sans","Inter","Roboto","Lexend","Atkinson Hyperlegible","OpenDyslexic"]); args=parser.parse_args()
if not (sys.platform.startswith('linux') or sys.platform in ('win32','darwin')):
    raise SystemExit('Automatic font installation is not supported on this platform.')
from platform_support import data_root
root=data_root()/'fonts' if sys.platform in ('win32','darwin') else Path.home()/'.local/share/fonts/tidetab'
root.mkdir(parents=True,exist_ok=True)
log_path=root.parent/'font-install.log'
log_path.write_text('', encoding='utf-8')
def report(*parts):
    message=' '.join(map(str,parts))
    with log_path.open('a',encoding='utf-8') as log: log.write(message+'\n')
    print(message,flush=True)
def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'TideTab-font-setup'}),timeout=30) as r: return r.read()
        except Exception:
            if attempt==2: raise
            time.sleep(2**attempt)
def save(url,path):
    data=get(url)
    if path.suffix.lower() in ('.ttf','.otf') and (len(data)<12 or data[:4] not in (b'\x00\x01\x00\x00',b'OTTO',b'true',b'ttcf')):
        raise RuntimeError('Invalid font file: '+path.name)
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix(path.suffix+'.part'); tmp.write_bytes(data); tmp.replace(path)
failed=[]
for name,repo,folder in [('Google Sans','google/fonts','ofl/googlesans'),('Google Sans Text','google/fonts','ofl/googlesanstext'),('Inter','google/fonts','ofl/inter'),('Roboto','google/fonts','ofl/roboto'),('Lexend','google/fonts','ofl/lexend'),('Atkinson Hyperlegible','google/fonts','ofl/atkinsonhyperlegible'),('OpenDyslexic','antijingoist/opendyslexic','')]:
    if args.only and name != args.only: continue
    try:
        report("Downloading",name)
        dest=root/name
        if folder:
            entries=json.loads(get(f'https://api.github.com/repos/{repo}/contents/{folder}'))
            files=[(e['name'],e['download_url']) for e in entries if e['name'].endswith('.ttf') or e['name']=='OFL.txt']
        else:
            meta=json.loads(get(f'https://api.github.com/repos/{repo}')); branch=meta['default_branch']
            tree=json.loads(get(f'https://api.github.com/repos/{repo}/git/trees/{quote(branch)}?recursive=1'))['tree']
            paths=[e['path'] for e in tree if e['type']=='blob']
            fonts=[p for p in paths if Path(p).name.lower() in ('opendyslexic-regular.otf','opendyslexic-bold.otf','opendyslexic-italic.otf','opendyslexic-bolditalic.otf','opendyslexic-regular.ttf','opendyslexic-bold.ttf','opendyslexic-italic.ttf','opendyslexic-bolditalic.ttf')]
            if not fonts: raise RuntimeError('No upstream font files found')
            licenses=[p for p in paths if '/' not in p and ('license' in p.lower() or 'ofl' in p.lower())]
            files=[(Path(p).name,f'https://raw.githubusercontent.com/{repo}/{quote(branch)}/{quote(p)}') for p in fonts+licenses]
        if not any(n.endswith(('.ttf','.otf')) for n,u in files): raise RuntimeError('No font files found')
        for n,u in files: save(u,dest/n)
        report('Installed',name)
    except Exception as e: failed.append(name); report(name,':',e)
import subprocess
if sys.platform.startswith('linux'): subprocess.run(['fc-cache','-f',str(root)],check=False)
if failed: report('Unavailable fonts: '+', '.join(failed)); sys.exit(1)
report('Font setup complete.')
