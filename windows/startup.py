"""Select remembered accounts without blocking startup on network/keyring I/O."""
import json, re, time

def account_meta(root):
    try:
        data=json.loads((root/'account.json').read_text())
        uid=data.get('uid','')
        if re.fullmatch(r'[a-f0-9]{32}',uid) and root.name in ('google_'+uid,'email_'+uid):return data
    except (OSError,ValueError,TypeError,AttributeError):pass
    return None

def remembered_profiles(base):
    candidates=[]
    for root in (base/'profiles').glob('*'):
        if not account_meta(root):continue
        try:
            marker=root/'last-used'
            stamp=marker.stat().st_mtime_ns if marker.exists() else max(p.stat().st_mtime_ns for p in (root/'account.json',root/'state.json') if p.exists())
            candidates.append((stamp,root.name,root))
        except OSError:continue
    return [entry[2] for entry in sorted(candidates, reverse=True)]

def choose_profile(base):
    candidates=remembered_profiles(base)
    return candidates[0] if candidates else base

def mark_used(root):
    if account_meta(root):
        try:(root/'last-used').touch()
        except OSError:pass
