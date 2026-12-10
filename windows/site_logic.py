"""Validated origin keys and independent permission decisions."""
from urllib.parse import urlsplit
import math

PERMISSIONS={'MediaVideoCapture':'Camera','MediaAudioCapture':'Microphone','Geolocation':'Location','Notifications':'Notifications'}

def origin_key(url, host_only=False):
    try:
        u=urlsplit(url)
        if u.scheme not in ('http','https') or not u.hostname: return ''
        host=u.hostname.lower().rstrip('.')
        if ':' in host: host='['+host+']'
        if host_only: return host
        port=u.port
        return u.scheme+'://'+host+(':'+str(port) if port and port!=(443 if u.scheme=='https' else 80) else '')
    except (ValueError,TypeError): return ''

def zoom_value(mapping,url):
    key=origin_key(url,True)
    try: value=float(mapping.get(key,1.0)) if key else 1.0
    except (AttributeError,ValueError,TypeError): return 1.0
    return value if math.isfinite(value) and .25<=value<=5 else 1.0

def permission_decision(rules,origin,kind):
    row=rules.get(origin,{}) if isinstance(rules,dict) else {}
    if not isinstance(row,dict): return 'Ask'
    if kind=='MediaAudioVideoCapture':
        a=permission_decision(rules,origin,'MediaAudioCapture'); b=permission_decision(rules,origin,'MediaVideoCapture')
        return 'Block' if 'Block' in (a,b) else 'Allow' if a==b=='Allow' else 'Ask'
    value=row.get(kind,'Ask')
    return value if kind in PERMISSIONS and value in ('Allow','Block') else 'Ask'
