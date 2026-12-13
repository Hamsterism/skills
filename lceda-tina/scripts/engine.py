import ctypes as c
from ctypes import wintypes as w
u=c.WinDLL('user32')
def windows(pid):
 out=[]
 @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
 def cb(h,l):
  p=w.DWORD()
  u.GetWindowThreadProcessId(h,c.byref(p))
  if p.value==pid:
   a,b=c.create_unicode_buffer(256),c.create_unicode_buffer(256)
   u.GetClassNameW(h,a,256)
   u.GetWindowTextW(h,b,256)
   out.append((h,a.value,b.value,u.IsWindowVisible(h)))
  return True
 u.EnumWindows(cb,0)
 for h,*_ in out.copy():u.EnumChildWindows(h,cb,0)
 return out
def read(h):
 b=c.create_unicode_buffer(2000)
 u.SendMessageW(h,13,2000,b)
 return b.value

import subprocess,time,math
from PIL import Image
def capture(h,path):
 r=w.RECT()
 u.GetWindowRect(h,c.byref(r))
 x,y=r.right-r.left,r.bottom-r.top
 g=c.windll.gdi32
 dc=u.GetWindowDC(h)
 m=g.CreateCompatibleDC(dc)
 b=g.CreateCompatibleBitmap(dc,x,y)
 g.SelectObject(m,b)
 u.PrintWindow(h,m,0)
 buf=c.create_string_buffer(x*y*4)
 g.GetBitmapBits(b,len(buf),buf)
 im=Image.frombytes('RGB',(x,y),buf.raw,'raw','BGRX')
 im.save(path)

def simulate(exe,deck,mode,out):
 si=subprocess.STARTUPINFO()
 si.dwFlags=1
 proc=subprocess.Popen([str(exe)],cwd=exe.parent,startupinfo=si)
 def find(k,title=None,parent=None,visible=True):
  return next((h for h,a,b,v in windows(proc.pid) if a==k and (not visible or v)
    and (title is None or b==title) and (not parent or u.IsChild(parent,h))),0)
 def wait(k,**kw):
  for _ in range(6000 if k=='TDFWindow' else 200):
   time.sleep(.1)
   if proc.poll()!=None: raise RuntimeError('TINA exited or reused another process')
   dialog=find('TMessageForm')
   if dialog:
    cancel=find('TButton','Cancel',dialog)
    if cancel and find('TMessageForm','Warning') and k in ('TSchematicEditor','TNetlistEditor'):
     post(cancel,245)
     time.sleep(.4)
     continue
    capture(dialog,out/'dialog.png')
    raise RuntimeError('TINA dialog, inspect dialog.png')
   h=find(k,**kw)
   if h:return h
  raise TimeoutError(k)
 def post(h,msg,arg=0):
  if not h or not u.PostMessageW(h,msg,arg,0):raise RuntimeError('window unavailable')
 def command(h,label):
  def scan(m):
   for i in range(u.GetMenuItemCount(m)):
    b=c.create_unicode_buffer(160)
    u.GetMenuStringW(m,i,b,160,1024)
    if b.value.replace('&','').split('\t')[0]==label:return u.GetMenuItemID(m,i)
    r=scan(u.GetSubMenu(m,i))
    if r:return r
  n=scan(u.GetMenu(h))
  if not n:raise RuntimeError(label)
  post(h,273,n)
 try:
  main=wait('TSchematicEditor',visible=False)
  time.sleep(1)
  wait('TSchematicEditor',visible=False)
  command(main,'Netlist Editor')
  editor=wait('TNetlistEditor')
  memo=wait('TMemo',parent=editor)
  if read(memo).strip():raise RuntimeError('nonempty editor')
  u.SendMessageW(memo,12,0,deck.replace('\n','\r\n'))
  time.sleep(.4)
  if mode=='dc':
   menu=u.GetMenu(editor)
   # Duplicated command names in AC/DC menus
   sub=u.GetSubMenu(menu,2)
   for i in range(u.GetMenuItemCount(sub)):
    b=c.create_unicode_buffer(80)
    u.GetMenuStringW(sub,i,b,80,1024)
    if b.value.replace('&','')=='DC Analysis':
     commandHolder=u.GetSubMenu(sub,i)
     post(editor,273,u.GetMenuItemID(commandHolder,0))
     break
   h=wait('TSpiceAskVoltagesDlg')
   time.sleep(.3)
   capture(h,out/'result.png')
   return 'DC: read result.png (visible rows only)'
  command(editor,'Transient...' if mode=='tran' else 'AC Transfer Characteristic...')
  dlg=wait('TTranAnalDlg' if mode=='tran' else 'TACTransferDlg')
  time.sleep(.25)
  capture(dlg,out/'settings.png')
  post(find('TBitBtn','OK',dlg),245)
  chart=wait('TDFWindow')
  time.sleep(.7)
  capture(chart,out/'result.png')
  command(chart,'As Text...')
  save=wait('#32770')
  path=out/'wave.txt'
  edit=wait('Edit',parent=save)
  u.SendMessageW(edit,12,0,str(path))
  post(u.GetDlgItem(save,1),245)
  last=-1
  stable=0
  for _ in range(3000):
   time.sleep(.1)
   size=path.stat().st_size if path.exists() else 0
   stable=stable+1 if size and size==last and not find('#32770') else 0
   last=size
   if stable>=15:
    handle=c.windll.kernel32.CreateFileW(str(path),0x80000000,0,None,3,0,None)
    if handle!=-1:
     c.windll.kernel32.CloseHandle(handle)
     break
  else:raise TimeoutError('wave export')
  time.sleep(.4)
  return path
 finally:
  if proc.poll()==None:proc.terminate()



