"""Windowed launcher with a persistent crash log; keeps browser arguments."""
import ctypes
import runpy
import sys
import traceback
from pathlib import Path
from platform_support import data_root

if __name__ == '__main__':
    log_dir = data_root() / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / 'startup.log'
    with log_path.open('a', encoding='utf-8', buffering=1) as log:
        sys.stdout = sys.stderr = log
        try:
            import faulthandler
            faulthandler.enable(file=log)
            runpy.run_path(str(Path(__file__).with_name('main.py')), run_name='__main__')
        except SystemExit:
            raise
        except Exception:
            traceback.print_exc(file=log)
            ctypes.windll.user32.MessageBoxW(None, f'TideTab failed to start. See {log_path}', 'TideTab', 0x10)
            sys.exit(1)
