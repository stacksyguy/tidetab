"""Local index of saved HTTPS origins; secrets stay in the existing vault."""
from password_logic import secure_origin

def indexed_origins(state):
    rows=state.get('password_origins',[])
    if not isinstance(rows,list):return []
    return sorted({x for x in rows if isinstance(x,str) and len(x)<=2048 and secure_origin(x)==x})

def update_origin(state,origin,present):
    if not isinstance(origin,str) or len(origin)>2048 or secure_origin(origin)!=origin:raise ValueError('Invalid HTTPS origin')
    rows=set(indexed_origins(state))
    if present:rows.add(origin)
    else:rows.discard(origin)
    state['password_origins']=sorted(rows)
    return state['password_origins']
