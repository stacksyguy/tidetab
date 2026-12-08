"""Cross-process application update gate; OS releases locks on process death."""
import os, time, hashlib
from pathlib import Path
from contextlib import contextmanager

def lock(path, wait=True):
    f=open(path,'a+b'); f.seek(0,2)
    if not f.tell(): f.write(b'0'); f.flush()
    f.seek(0)
    try:
        if os.name=='nt':
            import msvcrt
            while True:
                try: msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1); break
                except OSError:
                    if not wait: raise
                    time.sleep(.1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        return f
    except BaseException: f.close(); raise

def directory(base,target):
    p=Path(base)/'updates'/hashlib.sha256(str(Path(target).resolve()).encode()).hexdigest()[:24]; p.mkdir(parents=True,exist_ok=True); return p

def register(base,target):
    p=directory(base,target)
    with lock(p/'gate'):
        return lock(p/f'process-{os.getpid()}')

@contextmanager
def exclusive(base,target):
    p=directory(base,target)
    with lock(p/'gate'):
        for item in p.glob('process-*'):
            try:
                with lock(item,False): pass
            except OSError: raise RuntimeError('Another TideTab window is open. Close all windows and retry the update.')
            item.unlink(missing_ok=True)
        yield
