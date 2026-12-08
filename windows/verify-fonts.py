"""Verify fonts through the same Qt application-font API used by TideTab."""
from platform_support import data_root
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFontDatabase
import sys

FAMILIES = ('Google Sans', 'Google Sans Text', 'Inter', 'Roboto', 'Lexend',
            'Atkinson Hyperlegible', 'OpenDyslexic')

def main():
    app = QApplication([])
    failed = []
    for family in FAMILIES:
        loaded = set()
        for path in (data_root() / 'fonts' / family).glob('*'):
            if path.suffix.lower() not in ('.ttf', '.otf'):
                continue
            font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id >= 0:
                loaded.update(QFontDatabase.applicationFontFamilies(font_id))
        print(f'{family}: {sorted(loaded)}', flush=True)
        if family.casefold() not in {name.casefold() for name in loaded}:
            failed.append(family)
    if failed:
        print('Font verification failed: ' + ', '.join(failed), file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
