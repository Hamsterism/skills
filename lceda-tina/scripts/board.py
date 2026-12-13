import zipfile,json,collections,math,csv
from collections import defaultdict

def load(path):
 parts={}
 if path.suffix.lower()=='.csv':
  for r in csv.DictReader(path.open(encoding='utf-8-sig')):
   a=parts.setdefault(r['ref'],dict(value=r['value'],pins={}))
   if r['pin'] in a['pins'] or a['value']!=r['value']:raise ValueError(r)
   a['pins'][r['pin']]=r['net']
   if r.get('label'):a.setdefault('labels',{})[r['pin']]=r['label']
  return parts,[]
 with zipfile.ZipFile(path) as z:
  src,=[n for n in z.namelist() if n.endswith('.epru')]
  data=z.read(src).decode('utf-8-sig')
 docs=[]
 for line in data.split('\n'):
  if '||' not in line:continue
  head,body=line.rstrip().removesuffix('|').split('||',1)
  h=json.loads(head)
  if not body:continue
  b=json.loads(body)
  if h['type']=='DOCHEAD':
   d=defaultdict(dict)
   docs.append((b['docType'],b['uuid'],d))
  elif b:d[h['type']][h.get('id')]=b
 def attrs(d):
  a=defaultdict(dict)
  for b in d['ATTR'].values():a[b['parentId']][b['key']]=b.get('value')
  return a
 symbols={uid:(d,attrs(d)) for k,uid,d in docs if k=='SYMBOL'}
 devices={uid:d['META']['META']['attributes'] for k,uid,d in docs if k=='DEVICE'}
 pcb={}
 issues=[]
 boards=[d for k,_,d in docs if k=='PCB']
 if len(boards)==1:
  d=boards[0]
  a=attrs(d)
  for key,b in d['PAD_NET'].items():
   _,i,p,*_=json.loads(key)
   uid=d['COMPONENT'][i]['attrs'].get('Unique ID')
   if uid:pcb.setdefault(uid,(a[i].get('Designator'),{}))[1][p]=b['padNet']
 if sum(k=='SCH' for k,_,_ in docs)>1:raise ValueError('select one schematic via exported CSV')
 for k,_,d in docs:
  if k!='SCH_PAGE':continue
  a=attrs(d)
  wires=[]
  for b in d['LINE'].values():
   net=a[b.get('lineGroup')].get('NET')
   if net:wires.append((b['startX'],b['startY'],b['endX'],b['endY'],net))
  for i,b in d['COMPONENT'].items():
   info={**devices.get(a[i].get('Device'),{}),**b.get('attrs',{}),**a[i]}
   pr,pads=pcb.get(info.get('Unique ID'),(None,{}))
   ref=info.get('Designator') or pr
   if not ref or '?' in ref:
    if info.get('Convert to PCB')=='yes':issues.append('missing ref '+i)
    continue
   if ref in parts:raise ValueError('multi-unit or duplicate '+ref+' use CSV')
   if pr and ref!=pr:issues.append(ref+' PCB ref '+pr)
   pins={}
   parts[ref]=dict(value=info.get('Value') or '',model=info.get('Manufacturer Part') or b['partId'],pins=pins)
   sym,sa=symbols[info['Symbol']]
   theta=-math.radians(b['rotation'])
   for j,p in sym['PIN'].items():
    if p['partId']!=b['partId']:continue
    num=str(sa[j]['Pin Number'])
    parts[ref].setdefault('labels',{})[num]=sa[j].get('Pin Name') or ''
    z=complex(-p['x'] if b['isMirror'] else p['x'],p['y'])*complex(math.cos(theta),math.sin(theta))
    x,y=round(z.real+b['x'],5),round(z.imag+b['y'],5)
    nets={n for l,t,r,v,n in wires if min(l,r)<=x<=max(l,r) and min(t,v)<=y<=max(t,v) and abs((x-l)*(v-t)-(y-t)*(r-l))<1e-5}
    if len(nets)>1:issues.append(ref+'.'+num+' ambiguous')
    net=next(iter(nets),'')
    if num in pads and pads[num]!=net:issues.append(f'{ref}.{num} SCH={net} PCB={pads[num]}')
    pins[num]=net
   if not pins:issues.append(ref+' no pins')
 if not parts:raise ValueError('no components')
 return parts,issues


