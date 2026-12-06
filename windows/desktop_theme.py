"""Resolve desktop appearance before the browser overrides Qt's palette."""
import os, sys, subprocess, re, configparser
from pathlib import Path
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtCore import Qt

def setting(*args):
    try:return subprocess.check_output(args,stderr=subprocess.DEVNULL,text=True,timeout=1.5).strip()
    except (OSError,subprocess.SubprocessError):return ''

def resolve_dark(gtk, theme, portal, fallback):
    gtk=gtk.strip("'\"").lower()
    if gtk=='prefer-dark': return True
    if gtk=='prefer-light': return False
    if 'dark' in theme.lower(): return True
    config=Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config')))
    for version in ('gtk-4.0','gtk-3.0'):
        parser=configparser.ConfigParser(interpolation=None)
        try:
            parser.read(config/version/'settings.ini')
            if parser.getboolean('Settings','gtk-application-prefer-dark-theme',fallback=False): return True
            if 'dark' in parser.get('Settings','gtk-theme-name',fallback='').lower(): return True
        except (OSError,ValueError,configparser.Error): pass
    if portal in ('1','2'): return portal=='1'
    return fallback

def picker_palette(app):
    p=QPalette(app.palette()); R=QPalette.ColorRole
    if sys.platform == 'win32':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                dark = not bool(winreg.QueryValueEx(key, 'AppsUseLightTheme')[0])
        except OSError:
            return p
        colors=('#202020','#2b2b2b','#f4f4f4','#484848') if dark else ('#f3f3f3','#ffffff','#202020','#d5d5d5')
        bg,base,fg,line=map(QColor,colors)
        for role,color in [(R.Window,bg),(R.Base,base),(R.Button,base),(R.WindowText,fg),(R.Text,fg),(R.ButtonText,fg),(R.Mid,line)]:p.setColor(role,color)
        return p
    if not sys.platform.startswith('linux'): return p
    portal=setting('gdbus','call','--session','--dest','org.freedesktop.portal.Desktop','--object-path','/org/freedesktop/portal/desktop','--method','org.freedesktop.portal.Settings.Read','org.freedesktop.appearance','color-scheme')
    scheme=re.search(r'uint32\s+([12])',portal)
    gtk=setting('gsettings','get','org.gnome.desktop.interface','color-scheme')
    theme=os.environ.get('GTK_THEME') or setting('gsettings','get','org.gnome.desktop.interface','gtk-theme')
    dark=resolve_dark(gtk, theme, scheme.group(1) if scheme else '', p.color(R.Window).lightness()<128)
    colors=('#242424','#303030','#f4f4f4','#484848') if dark else ('#f4f4f4','#ffffff','#242424','#d5d5d5')
    bg,base,fg,line=map(QColor,colors)
    for role,color in [(R.Window,bg),(R.Base,base),(R.Button,base),(R.WindowText,fg),(R.Text,fg),(R.ButtonText,fg),(R.Mid,line)]:p.setColor(role,color)
    accent=setting('gsettings','get','org.gnome.desktop.interface','accent-color').strip("'\"")
    accents={'blue':'#3584e4','teal':'#2190a4','green':'#3a944a','yellow':'#c88800','orange':'#ed5b00','red':'#e62d42','pink':'#d56199','purple':'#9141ac','slate':'#6f8396'}
    if accent in accents:p.setColor(R.Highlight,QColor(accents[accent]))
    return p


def browser_colors(p):
    R=QPalette.ColorRole
    bg,base,fg,line,highlight=[p.color(r) for r in (R.Window,R.Base,R.WindowText,R.Mid,R.Highlight)]
    def blend(a,b,t):
        return QColor.fromRgbF(*(x*(1-t)+y*t for x,y in zip(a.getRgbF()[:3],b.getRgbF()[:3])))
    return tuple(c.name() for c in (bg,base,fg,blend(fg,bg,.35),blend(base,highlight,.22),line))
