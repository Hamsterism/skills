import argparse,json,re,hashlib,os
from pathlib import Path
from board import load

def dump(p,data):
 p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')

def value(s,k):
 s=str(s).strip().replace('μ','u').replace('µ','u')
 unit={'R':'(?:ohms?|Ω)','L':'H','C':'F'}[k]
 s=re.sub(unit+'$','',s,flags=re.I)
 if k=='R':s=re.sub(r'(?<=\d)[Rr](?=\d|$)','.',s)
 s=re.sub(r'^(\d+)([kKMGmunp])(\d+)$',r'\1.\3\2',s)
 if not re.fullmatch(r'(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+|[pnumkKMGg]|[Mm][Ee][Gg])?',s) or float(re.match(r'[\d.]+',s)[0])==0:
  raise ValueError('verify value or model: '+s)
 return s[:-1]+'MEG' if s.endswith('M') else s

def build(parts,c,records):
 nodes={c.get('ground','GND'):'0'}
 def node(n):
  if not n:raise ValueError('open pin')
  return nodes.setdefault(n,str(len(nodes)))
 rows=['LCEDA simulation']
 refs=c.get('include',list(parts))
 if not refs or len(set(refs))!=len(refs):raise ValueError('empty/duplicate selection')
 for ref in refs:
  a=parts[ref]
  spec=c.get('models',{}).get(ref)
  if spec:
   kind,order,tail=spec
   if kind not in ('X','D','Q','M','J','S','E','G','R','L','C','V','I'):raise ValueError(kind)
  else:
   kind=ref[0].upper()
   if kind not in 'RLC' or set(a['pins'])!={'1','2'}:raise ValueError('model required '+ref)
   order=['1','2']
   tail=value(c.get('values',{}).get(ref,a['value']),kind)
  pins=[node(a['pins'][str(p)]) for p in order]
  rows.append(' '.join([kind+str(len(rows)),*pins,tail]))
 if not c.get('sources'):raise ValueError('define excitation')
 for name,pos,neg,tail in c['sources']:
  if not re.fullmatch('[VRICL][A-Za-z0-9_]+',name):raise ValueError(name)
  rows.append(' '.join([name,node(pos),node(neg),tail]))
 names=[r.split()[0].upper() for r in rows[1:]]
 if len(names)!=len(set(names)):raise ValueError('duplicate SPICE name')
 if any('\n' in r or '\r' in r for r in rows):raise ValueError('multiline value')
 if '0' not in [n for r in rows[1:] for n in r.split()[1:3]]:raise ValueError('ground missing')
 probes=c['probes']
 if not probes or any(n not in nodes or nodes[n]=='0' for n in probes):raise ValueError('check probes')
 mode=c['mode']
 for path in sorted({item['file'] for item in records.values()}):
  rows.append(f'.lib "{path}"')
 if mode not in ('dc','ac','tran'):raise ValueError(mode)
 if mode!='dc':
  scalar=r'(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+|meg|[pnumkg])?'
  prefix=r'(?:dec|oct|lin) +[1-9]\d* +' if mode=='ac' else ''
  if not re.fullmatch(prefix+scalar+' +'+scalar,c['range'],re.I):
   raise ValueError('expected DEC 50 10 100k or 1u 8m')
  rows+=['.'+mode+' '+c['range'],'.print '+mode+' '+' '.join('V('+nodes[n]+')' for n in probes)]
 if c.get('library'):
  lib=Path(c['library']).read_text(encoding='ascii')
  if re.search(r'(?im)^\s*\.(?:inc|lib|control|end\b|shell)',lib):raise ValueError('flatten model library')
  rows.append(lib)
 return '\n'.join(rows+['.end','']),nodes,dict(zip(refs,names))

def main():
 p=argparse.ArgumentParser()
 p.add_argument('board',type=Path)
 p.add_argument('case',type=Path,nargs='?')
 p.add_argument('--out',type=Path,default=Path('tina-results'))
 p.add_argument('--run',action='store_true')
 p.add_argument('--refresh',action='store_true')
 args=p.parse_args()
 parts,issues=load(args.board)
 root=args.out.resolve()/hashlib.sha256(args.board.read_bytes()).hexdigest()[:12]
 root.mkdir(parents=True,exist_ok=True)
 opens=[ref+'.'+p for ref,a in parts.items() for p,n in a['pins'].items() if not n]
 dump(root/'board.json',dict(parts=parts,issues=issues,open_or_unresolved=opens))
 if opens:print(len(opens),'open or unresolved pins',opens[:4])
 print(root,len(parts),'parts',sum(bool(n) for a in parts.values() for n in a['pins'].values()),'connected pins',len(issues),'issues',issues[:3])
 if not args.case:return
 c=json.loads(args.case.read_text(encoding='utf-8-sig'))
 refs=c.get('include',list(parts))
 if any(i.startswith('missing ref') or i.split('.')[0].split()[0] in refs for i in issues):raise ValueError('resolve connectivity first')
 exe=Path(os.getenv('TINA_EXE',r'D:\Program Files (x86)\DesignSoft\Tina 9 - TI\TINA.EXE'))
 from models import resolve
 records=resolve(parts,c,exe)
 deck,nodes,names=build(parts,c,records)
 for ref,m in records.items():print(ref,m['name'],m['file'])
 scripts=b''.join(f.read_bytes() for f in sorted(Path(__file__).parent.glob('*.py')))
 key=hashlib.sha256(args.case.read_bytes()+deck.encode('ascii')+str(exe).encode()+str(exe.stat().st_mtime_ns if exe.exists() else 0).encode()+scripts+json.dumps(records).encode()).hexdigest()[:16]
 out=root/key
 out.mkdir(exist_ok=True)
 dump(out/'mapping.json',dict(nodes=nodes,devices=names,builtin=records,excluded=sorted(set(parts)-set(refs)),case=c))
 (out/'input.cir').write_text(deck,encoding='ascii')
 print(out,len(names),'selected',len(parts)-len(names),'excluded')
 if not args.run:return
 report=out/'summary.txt'
 cached=Path(report.read_text(encoding='utf8').splitlines()[0]) if report.exists() else None
 required=['result.png'] if c['mode']=='dc' else ['wave.txt','metrics.json','curves.png']
 if args.refresh or not cached or not all((cached/f).is_file() for f in required):
  import engine,tempfile
  dest=Path(tempfile.mkdtemp(dir=out,prefix='run-'))
  result=engine.simulate(exe,deck,c['mode'],dest)
  if c['mode']!='dc':
   from waves import analyze
   result=analyze(dest,c,nodes)
  report.write_text(str(dest)+'\n'+result,encoding='utf8')
 else:print('cached')
 print(report.read_text(encoding='utf8')[:1200])

if __name__=='__main__':main()
