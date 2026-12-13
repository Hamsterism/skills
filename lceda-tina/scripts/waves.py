"""Streaming TINA analysis, bounded by plot width and requested probe count."""
import re,math,json
from PIL import Image,ImageDraw,ImageFont

def scalar(s):
    m=re.fullmatch(r'([\d.]+(?:e[+-]?\d+)?)(meg|[pnumkg])?',str(s).lower())
    if not m:raise ValueError(s)
    return float(m[1])*dict(zip([None,'p','n','u','m','k','meg','g'],[1,1e-12,1e-9,1e-6,.001,1e3,1e6,1e9]))[m[2]]

class Trace:
    def __init__(self,name,start,end,ac,log,window,zoom):
        self.name,self.ac,self.log=name,ac,log
        self.start,self.end=start,end
        self.window=window
        self.t=self.v=None
        self.area=self.n=0
        self.lo=self.low=math.inf
        self.hi=self.high=-math.inf
        self.plots=[(start,end,{})]
        if not ac:self.plots.append((end-zoom,end,{}))

    def add(self,t,y):
        if self.t is None:self.first=t
        elif t<self.t:raise ValueError('unordered axis '+self.name)
        if not self.ac and self.t is not None and t>self.window and t>self.t:
            a=max(self.window,self.t)
            ya=self.v+(y-self.v)*(a-self.t)/(t-self.t)
            self.area+=(t-a)*(ya+y)/2
            self.low=min(self.low,ya,y)
            self.high=max(self.high,ya,y)
        self.n+=1
        self.lo=min(self.lo,y)
        self.hi=max(self.hi,y)
        self.t,self.v=t,y
        for left,right,bins in self.plots:
            if t<left:continue
            x=math.log(t/left)/math.log(right/left) if self.log else (t-left)/(right-left)
            k=min(999,max(0,int(1000*x)))
            if k not in bins:bins[k]=[y,y]
            else:
                b=bins[k]
                if y<b[0]:b[0]=y
                if y>b[1]:b[1]=y

    def stats(self):
        if self.n<2 or abs(self.t-self.end)>self.end*1e-5 or abs(self.first-self.start)>self.end*1e-6:
            raise ValueError(f'incomplete range {self.name}: {self.first}..{self.t}, expected {self.start}..{self.end}')
        r=dict(name=self.name,n=self.n,min=self.lo,max=self.hi,last=self.v)
        if not self.ac:
            if self.t<=self.window or self.first>self.window:raise ValueError('invalid tail window')
            r.update(tail_start=self.window,mean=self.area/(self.t-self.window),low=self.low,high=self.high,pp=self.high-self.low)
        return r

def render(traces,path):
    panels=[(tr,a,b,bins) for tr in traces for a,b,bins in tr.plots]
    image=Image.new('RGB',(1190,260*len(panels)+15),'white')
    draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
    def label(x,y,s):draw.text((x,y),s,font=font,fill='#15364b')
    for j,(tr,a,b,bins) in enumerate(panels):
        y=260*j+50
        unit='Hz' if tr.ac else 's'
        label(25,y-40,f'{tr.name}     {a:.7g} – {b:.7g} {unit}'+('   log' if tr.log else ''))
        low=min(v[0] for v in bins.values())
        high=max(v[1] for v in bins.values())
        if high==low:low-=.001;high+=.001
        for i in range(5):
            draw.line((130,y+i*40,1130,y+i*40),fill='#d5e1eb')
            label(8,y+i*40-11,f'{high-(high-low)*i/4:.6g}')
            x=a*(b/a)**(i/4) if tr.log else a+(b-a)*i/4
            label(110+250*i,y+168,f'{x:.6g}')
        prev=None
        for k,(lo,hi) in bins.items():
            top=y+160*(high-hi)/(high-low)
            bottom=y+160*(high-lo)/(high-low)
            point=(130+k,(top+bottom)/2)
            if prev:draw.line((prev,point),fill='#087f84',width=2)
            draw.line((130+k,top,130+k,bottom),fill='#087f84')
            prev=point
    image.save(path)

def analyze(out,c,nodes):
    ac=c['mode']=='ac'
    words=c['range'].split()
    end=scalar(words[-1])
    start=scalar(words[-2]) if ac else 0
    window=end-scalar(c.get('tail',end*.2))
    zoom=scalar(c.get('zoom',end*.01))
    if not 0<=start<end or not 0<=window<end or not 0<zoom<=end:raise ValueError('invalid range/tail/zoom')
    wanted={nodes[n]:n for n in c['probes']}
    seen=set()
    traces=[]
    active=[]
    currents=c.get('currents',{})
    derived=set()
    with (out/'wave.txt').open(encoding='ascii',errors='replace') as f:
        for line in f:
            if line.startswith('*'):
                labels=[s.strip() for s in line.strip().split('\t')]
                active=[]
                cols={}
                def register(name,idx,minus=None,scale=1):
                    tr=Trace(name,start,end,ac,ac and words[0].lower()!='lin',window,zoom)
                    traces.append(tr)
                    active.append((tr,idx,minus,scale))
                for idx,label in enumerate(labels[1:],1):
                    m=re.fullmatch(r'V(\d+)_0(.*)',label,re.I)
                    if m and m[1] in wanted:
                        n=wanted[m[1]]
                        seen.add(n)
                        cols[n]=idx
                        register(n+(m[2] or ' (V)'),idx)
                if not ac:
                    for name,(plus,minus,r) in currents.items():
                        if plus in cols and minus in cols:
                            if float(r)<=0:raise ValueError('sense resistance')
                            register(name+' (A)',cols[plus],cols[minus],float(r))
                            derived.add(name)
            elif line.strip() and active:
                row=list(map(float,line.split()))
                if len(row)!=len(labels) or not all(map(math.isfinite,row)):raise ValueError('bad export row')
                for tr,i,j,r in active:tr.add(row[0],row[i] if j is None else (row[i]-row[j])/r)
    if not wanted or seen!=set(wanted.values()) or set(currents)!=derived:
        raise ValueError(f'missing probes {set(wanted.values())-seen} or current pairs {set(currents)-derived}')
    stats=[tr.stats() for tr in traces]
    render(traces,out/'curves.png')
    (out/'metrics.json').write_text(json.dumps(stats,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
    return '\n'.join(' '.join(f'{k}={v:.8g}' if isinstance(v,float) else f'{k}={v}' for k,v in item.items()) for item in stats)

