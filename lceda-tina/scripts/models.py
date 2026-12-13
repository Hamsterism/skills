"""Read public TLD port manifests. Only TINA reads the encrypted payload."""
import re,hashlib
from pathlib import Path

def catalog(folder):
    for meta in sorted(folder.glob('*.tld')):
        lib=meta.with_suffix('.lib')
        if not lib.is_file():continue
        with lib.open('rb') as f:
            if b'<Encrypted Library>' not in f.read(64):continue
        for line in re.findall(rb'SUBCKT[ \t]+[ -~\t]+',meta.read_bytes(),re.I):
            tokens=re.split(r'\s+(?:\w+:|<|\[|;)',line.decode(),1)[0].split()
            if len(tokens)>2 and re.fullmatch(r'[\w.+-]+',tokens[1]):
                yield tokens[1],tokens[2:],lib

def resolve(parts,case,exe):
    records={}
    index=None
    specs=case.setdefault('models',{})
    for ref in case.get('include',parts):
        if ref in specs or ref[0].upper() in 'RLC':continue
        part=parts[ref]
        opt=case.get('builtin',{}).get(ref,{})
        if index is None:index=list(catalog(exe.parent/'SPICELIB'))
        candidates=[opt['name']] if 'name' in opt else [part.get('model',''),part.get('value','')]
        ids={str(s).strip().upper() for s in candidates if s}
        if ids & {'TPS5430DDAR','TPS5430DDA','TPS5430DDAT'}:ids.add('TPS5430')
        hits=[entry for entry in index if entry[0].upper() in ids and
              ('file' not in opt or entry[2].name.lower()==opt['file'].lower())]
        if len(hits)!=1:
            raise ValueError(f'{ref} {ids}: expected unique encrypted model, found {[(n,l.name) for n,_,l in hits]}; use builtin or models')
        name,ports,lib=hits[0]
        pins=part['pins']
        order=opt.get('pins')
        floating=set(map(str,opt.get('open',[])))
        if order is None and name.upper()=='TPS5430' and ' '.join(ports).upper()=='VIN NC NC1 ENA PHASE BOOT VSENSE GND':
            order=[7,2,3,5,8,1,4,6]
            floating.update(['2','3','5'])
            if pins.get('2') or pins.get('3') or ('9' in pins and pins['9']!=pins.get('6')):
                raise ValueError(ref+' check NC and PowerPAD')
        if order is None:
            labels={p:str(v).strip().upper() for p,v in part.get('labels',{}).items()}
            order=[]
            for port in ports:
                match=[p for p,label in labels.items() if label==port.upper()]
                if len(match)!=1:raise ValueError(f'{ref} verify builtin.pins for {name} {ports}')
                order.append(match[0])
            if len(set(order))!=len(order) or set(order)!=set(pins):raise ValueError(f'{ref} explicit pins required {ports}')
        order=list(map(str,order))
        if len(order)!=len(ports):raise ValueError(f'{ref} expected {ports}')
        for p in order:
            if p not in pins:raise ValueError(f'{ref} missing {p}')
            if not pins[p] and p in floating:pins[p]=f'__OPEN_{ref}_{p}'
        specs[ref]=['X',order,name]
        records[ref]=dict(name=name,ports=ports,pins=order,file=str(lib),
                          sha256=hashlib.sha256(lib.read_bytes()).hexdigest())
    return records

if __name__=='__main__':
    import os,sys
    exe=Path(os.getenv('TINA_EXE',r'D:\Program Files (x86)\DesignSoft\Tina 9 - TI\TINA.EXE'))
    entries=list(catalog(exe.parent/'SPICELIB'))
    print(len(entries),'encrypted subcircuit entries')
    if len(sys.argv)>1:
        for name,ports,path in entries:
            if sys.argv[1].upper() in name.upper():print(name,path.name,*ports)

