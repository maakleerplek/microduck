"""Minimal KiCad s-expression reader/writer."""
import re
_tok = re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+')
class Q(str):
    """quoted string"""
def parse(text):
    stack=[[]]
    for m in _tok.finditer(text):
        t=m.group(0)
        if t=='(':
            l=[]; stack[-1].append(l); stack.append(l)
        elif t==')': stack.pop()
        elif t[0]=='"': stack[-1].append(Q(t[1:-1].replace('\\"','"').replace('\\\\','\\')))
        else: stack[-1].append(t)
    return stack[0][0]
def dump(x, ind=0):
    if isinstance(x, list):
        simple = all(not isinstance(i, list) for i in x)
        if simple: return '('+' '.join(dump(i) for i in x)+')'
        out='('+dump(x[0])
        for i in x[1:]:
            if isinstance(i, list): out+='\n'+'  '*(ind+1)+dump(i, ind+1)
            else: out+=' '+dump(i)
        return out+'\n'+'  '*ind+')'
    if isinstance(x, Q): return '"'+x.replace('\\','\\\\').replace('"','\\"')+'"'
    if isinstance(x, float): return ('%.4f'%x).rstrip('0').rstrip('.')
    return str(x)
def find(x, key): return [i for i in x if isinstance(i, list) and i and i[0]==key]
def first(x, key):
    r=find(x,key); return r[0] if r else None
