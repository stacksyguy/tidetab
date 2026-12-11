"""Verified TLS for native browser requests, without global SSL monkeypatches."""
import ssl
from urllib.request import urlopen as _urlopen

def verified_context():
    try:
        import truststore
    except ImportError:
        truststore = None
    if truststore is not None:
        try:
            return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        except (ImportError, NotImplementedError):
            pass
    context = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        pass
    else:
        context.load_verify_locations(cafile=certifi.where())
    return context

def urlopen(request, *args, **kwargs):
    kwargs['context'] = verified_context()
    return _urlopen(request, *args, **kwargs)
