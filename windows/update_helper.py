"""Copied outside the application directory before launching."""
import json, os, subprocess, sys, time, traceback
from pathlib import Path
from update_core import apply_update
from update_guard import exclusive

def wait_for_parent(pid):
    if os.name=='nt':
        import ctypes
        k=ctypes.windll.kernel32; k.OpenProcess.restype=ctypes.c_void_p
        h=k.OpenProcess(0x00100000,False,pid)
        if h:
            try: k.WaitForSingleObject(ctypes.c_void_p(h),0xffffffff)
            finally: k.CloseHandle(ctypes.c_void_p(h))
    else:
        while True:
            try: os.kill(pid,0)
            except ProcessLookupError: return
            time.sleep(.2)

if __name__=='__main__':
    job=Path(sys.argv[1]); data=json.loads(job.read_text()); wait_for_parent(data['pid'])
    succeeded=False
    try:
        with exclusive(data['base'],data['target']): apply_update(data['record'],data['target'])
        succeeded=True
        job.unlink(); Path(data['record']['archive']).unlink(missing_ok=True)
        (Path(data['base'])/'updates'/'result.txt').write_text('Update installed successfully.')
    except Exception:
        (Path(data['base'])/'updates'/'result.txt').write_text('Update failed:\n'+traceback.format_exc())
    if data['restart'] and (succeeded or data['record'].get('kind')!='exe'):
        subprocess.Popen(data['command'],cwd=data['target'])
