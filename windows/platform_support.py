"""Platform boundaries; preserve existing Linux profile locations."""
import os
import sys
import shutil
import subprocess
from pathlib import Path


def data_root(platform=None, home=None, env=None):
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else Path(home)
    env = os.environ if env is None else env
    if platform == 'win32':
        return Path(env.get('LOCALAPPDATA') or home / 'AppData' / 'Local') / 'TideTab'
    if platform == 'darwin':
        return home / 'Library' / 'Application Support' / 'TideTab'
    # Existing installations always win; never silently migrate profiles.
    legacy = home / '.local' / 'share' / 'tidetab'
    if legacy.exists():
        return legacy
    xdg = Path(env.get('XDG_DATA_HOME') or home / '.local' / 'share')
    return (xdg if xdg.is_absolute() else home / '.local' / 'share') / 'tidetab'


def launch_browser(script, *args):
    options = {'start_new_session': True} if os.name != 'nt' else {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP}
    return subprocess.Popen([sys.executable, str(script), *args], **options)


def secret(action, uid, value=None):
    if sys.platform in ('win32', 'darwin'):
        import keyring
        if sys.platform == 'darwin':
            from keyring.backends.macOS import Keyring
            vault = Keyring()
        else:
            from keyring.backends.Windows import WinVaultKeyring
            vault = WinVaultKeyring()
        if action == 'store':
            vault.set_password('TideTab', uid, value)
            return ''
        if action == 'lookup':
            return vault.get_password('TideTab', uid) or ''
        if action == 'clear':
            if vault.get_password('TideTab', uid) is not None:
                vault.delete_password('TideTab', uid)
            return ''
        raise ValueError('Unknown credential action')
    if not sys.platform.startswith('linux'):
        raise RuntimeError('Secure account storage is not yet supported on this platform.')
    if not shutil.which('secret-tool'):
        raise RuntimeError('Install libsecret and unlock your desktop keyring to remember sign-in.')
    args = ['secret-tool', action]
    if action == 'store':
        args += ['--label=TideTab account session']
    args += ['application', 'TideTab', 'account', uid]
    result = subprocess.run(args, input=value, text=True, capture_output=True, timeout=20)
    if result.returncode and action in ('store', 'clear'):
        raise RuntimeError('Could not update session in desktop keyring.')
    return result.stdout.strip() if not result.returncode else ''
