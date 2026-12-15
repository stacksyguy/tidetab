"""Release selection and verified application-only updates (standard library)."""
import hashlib, json, os, re, shutil, sys, tempfile, zipfile, subprocess, ast
from pathlib import Path, PurePosixPath
from urllib.request import Request
from secure_http import urlopen
from urllib.parse import urlsplit, quote
VERSION='0.52.0-dev.12'
API='https://api.github.com/repos/stacksyguy/tidetab/releases'
PREFIX='https://github.com/stacksyguy/tidetab/releases/download/'
LIMIT=150*1024*1024

def version_key(tag):
    m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-(dev|alpha|beta|rc)\.(\d+))?',tag)
    if not m: return None
    return (*map(int,m.groups()[:3]), {'dev':0,'alpha':1,'beta':2,'rc':3,None:4}[m[4]],int(m[5] or 0))

def suffix(platform=sys.platform):
    return 'Windows-Installer-Kit' if platform=='win32' else 'macOS-Experimental' if platform=='darwin' else 'Linux'

def select(releases, platform=sys.platform, current=VERSION):
    options=[]
    for r in releases:
        tag=r.get('tag_name',''); key=version_key(tag)
        if r.get('draft') or key is None or key<=version_key(current): continue
        zip_name=f'TideTab-v{tag.lstrip("v")}-{suffix(platform)}.zip'
        assets={a.get('name'):a for a in r.get('assets',[]) if isinstance(a,dict)}
        names=['TideTab-Setup.exe',zip_name] if platform=='win32' else [zip_name]
        for name in names:
            if name not in assets: continue
            a=assets[name]; digest=a.get('digest') or ''
            sha=assets.get(name+'.sha256') or assets.get('SHA256SUMS.txt')
            if not re.fullmatch(r'sha256:[a-fA-F0-9]{64}',digest) and not sha: continue
            if not a.get('browser_download_url','').startswith(PREFIX): continue
            options.append((key, {'tag':tag,'name':name,'url':a['browser_download_url'],'digest':digest,'checksum_url':sha['browser_download_url'] if sha else None,'kind':'exe' if name.endswith('.exe') else 'zip'}))
            break
    return max(options,key=lambda x:x[0])[1] if options else None

def request(url,limit):
    if not (url.startswith(API+'?') or url.startswith(PREFIX)): raise ValueError('Unexpected release URL')
    with urlopen(Request(url,headers={'User-Agent':'TideTab/'+VERSION,'Accept':'application/vnd.github+json' if url.startswith(API) else 'application/octet-stream'}),timeout=25) as r:
        if urlsplit(r.geturl()).scheme!='https': raise ValueError('Insecure redirect')
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError('Release response exceeds size limit')
    return data

def check():
    releases=[]
    for page in range(1,11):
        batch=json.loads(request(API+f'?per_page=100&page={page}',8*1024*1024)); releases.extend(batch)
        if len(batch)<100: break
    return select(releases)

def hash_file(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def verify(path,expected):
    if not re.fullmatch('[a-f0-9]{64}',expected) or hash_file(path)!=expected: raise ValueError('SHA-256 verification failed')

def download(release, folder):
    expected=release['digest'].removeprefix('sha256:').lower()
    if not re.fullmatch('[a-f0-9]{64}',expected):
        lines=request(release['checksum_url'],1024*1024).decode().splitlines()
        matches=[m[1].lower() for line in lines if (m:=re.fullmatch(r'([a-fA-F0-9]{64})\s+\*?'+re.escape(release['name']),line.strip()))]
        if len(matches)!=1: raise ValueError('Missing or ambiguous SHA-256 checksum')
        expected=matches[0]
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    path=folder/release['name']; temp=path.with_suffix('.part')
    try:
        temp.write_bytes(request(release['url'],LIMIT)); verify(temp,expected); temp.replace(path)
    finally: temp.unlink(missing_ok=True)
    return {'archive':str(path),'sha256':expected,'tag':release['tag'],'kind':release.get('kind','zip')}

def payload(archive, stage):
    """Only replace application source/assets; never unpack arbitrary paths."""
    seen=set(); total=0; roots=set()
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            p=PurePosixPath(info.filename); parts=p.parts
            if p.is_absolute() or '..' in parts or '\\' in info.filename or ':' in info.filename: raise ValueError('Unsafe archive path')
            if info.is_dir(): continue
            if len(parts)<2: raise ValueError('Missing package root')
            roots.add(parts[0])
            if len(roots)>1: raise ValueError("Multiple package roots")
            rel=PurePosixPath(*parts[1:]); name=str(rel)
            if not ((len(rel.parts)==1 and rel.suffix=='.py') or (len(rel.parts)==2 and rel.parts[0]=='assets' and rel.suffix in ('.png','.ico','.icns'))): continue
            if name.casefold() in seen or (info.external_attr>>16)&0o170000==0o120000: raise ValueError('Duplicate or symlink in archive')
            seen.add(name.casefold()); total+=info.file_size
            if total>LIMIT: raise ValueError('Expanded package too large')
            dst=stage.joinpath(*rel.parts); dst.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as src, dst.open('wb') as out: shutil.copyfileobj(src,out)
    if not all((stage/n).is_file() for n in ('main.py','update_core.py','update_guard.py','update_helper.py','update_ui.py','welcome.py')): raise ValueError('Incomplete update package')
    for p in stage.glob('*.py'): compile(p.read_bytes(),str(p),'exec')

def apply_update(record,target):
    target=Path(target).resolve(); verify(record['archive'],record['sha256'])
    if record.get('kind')=='exe':
        return apply_windows_installer(record,target)
    if not (target/'main.py').is_file(): raise ValueError('Application directory missing')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage=Path(tmp)/'new'; stage.mkdir(); backup=Path(tmp)/'backup'; backup.mkdir(); payload(record['archive'],stage)
        changed=[]
        try:
            for src in sorted(stage.rglob('*')):
                if not src.is_file(): continue
                rel=src.relative_to(stage); dst=target/rel; old=backup/rel
                if dst.is_symlink() or dst.parent.is_symlink(): raise ValueError('Unsafe application path')
                dst.parent.mkdir(parents=True,exist_ok=True)
                if dst.exists(): old.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(dst,old)
                changed.append((dst,old)); os.replace(src,dst)
        except Exception:
            for dst,old in reversed(changed):
                if old.exists(): os.replace(old,dst)
                else: dst.unlink(missing_ok=True)
            raise


def installed_version(target):
    tree=ast.parse((Path(target)/'update_core.py').read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('Installed version could not be verified')

def apply_windows_installer(record,target):
    """Run only a verified release installer after the browser exits."""
    if sys.platform!='win32': raise ValueError('Windows installer on a non-Windows system')
    path=Path(record['archive']).resolve(); target=Path(target).resolve()
    expected_target=Path(os.environ['LOCALAPPDATA'])/'Programs'/'TideTab'
    if os.path.normcase(str(target))!=os.path.normcase(str(expected_target.resolve())):
        raise ValueError('EXE updates require the standard Windows installation directory; install manually instead.')
    if path.name!='TideTab-Setup.exe': raise ValueError('Unexpected Windows installer filename')
    if not (target/'main.py').is_file(): raise ValueError('Application directory missing')
    verify(path,record['sha256'])
    log=path.parent/'installer-update.log'; log.unlink(missing_ok=True)
    # Do not select optional tasks during updates; the installer preserves existing shortcuts/fonts.
    result=subprocess.run([str(path),'/SILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/TASKS=',f'/DIR={target}',f'/LOG={log}'],cwd=str(path.parent))
    if result.returncode!=0: raise RuntimeError(f'Windows installer failed (exit {result.returncode}). See {log}')
    if not log.is_file(): raise RuntimeError('Windows installer did not create a verification log')
    raw=log.read_bytes(); text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
    if 'TideTab: installation verified' not in text or 'TideTab ERROR:' in text:
        raise RuntimeError(f'Windows installation was not verified. See {log}')
    if installed_version(target)!=record['tag'].removeprefix('v'):
        raise RuntimeError('Installed version does not match the release tag')
    if not (target/'.venv'/'Scripts'/'pythonw.exe').is_file(): raise RuntimeError('Updated application launcher missing')
