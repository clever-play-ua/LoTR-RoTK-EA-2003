"""Run the scratch copy of the game on a hidden desktop, grab frames through the mailbox, always kill it."""
import ctypes as C, ctypes.wintypes as W, time, sys, os, struct
import numpy as np
from PIL import Image
k=C.WinDLL('kernel32',use_last_error=True); u=C.WinDLL('user32',use_last_error=True)
class SI(C.Structure): _fields_=[('cb',W.DWORD),('r',W.LPWSTR),('desk',W.LPWSTR),('t',W.LPWSTR)]+[(f'd{i}',W.DWORD) for i in range(8)]+[('sw',W.WORD),('cr',W.WORD),('p',C.c_void_p),('a',W.HANDLE),('b',W.HANDLE),('c',W.HANDLE)]
class PI(C.Structure): _fields_=[('hp',W.HANDLE),('ht',W.HANDLE),('pid',W.DWORD),('tid',W.DWORD)]
u.CreateDesktopW.restype=W.HANDLE
for f in (k.ReadProcessMemory,k.WriteProcessMemory): f.argtypes=[W.HANDLE,C.c_ulonglong,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)]
MB=0x9c9000
class Game:
    def __init__(s,exe,cwd,hidden=True,env=None):
        s.name=f'rotktest{os.getpid()}'
        s.desk=u.CreateDesktopW(s.name,None,None,0,0x10000000,None) if hidden else None
        si=SI();si.cb=C.sizeof(si);si.desk='winsta0\\'+s.name if hidden else None;s.p=PI()
        os.environ['__COMPAT_LAYER']='RunAsInvoker'
        if not k.CreateProcessW(None,C.create_unicode_buffer(f'"{exe}"'),None,None,False,0,None,cwd,C.byref(si),C.byref(s.p)): raise OSError(C.get_last_error())
        s.t0=time.time()
    def alive(s):
        e=W.DWORD();k.GetExitCodeProcess(s.p.hp,C.byref(e));return True if e.value==259 else hex(e.value)
    def read(s,a,n):
        b=C.create_string_buffer(n);m=C.c_size_t();k.ReadProcessMemory(s.p.hp,a,b,n,C.byref(m));return b.raw[:m.value]
    def write(s,a,d):
        m=C.c_size_t();return k.WriteProcessMemory(s.p.hp,a,d,len(d),C.byref(m))
    def u32(s,a): 
        d=s.read(a,4); return struct.unpack('<I',d)[0] if len(d)==4 else None
    def cstr(s,a,n=200): return s.read(a,n).split(b'\0')[0]
    def windows(s):
        out=[];CB=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
        def f(h,l):
            t=C.create_unicode_buffer(300);c=C.create_unicode_buffer(100);u.GetWindowTextW(h,t,300);u.GetClassNameW(h,c,100)
            kids=[]
            def g(h2,l2):
                t2=C.create_unicode_buffer(600);u.GetWindowTextW(h2,t2,600);kids.append(t2.value);return True
            u.EnumChildWindows(h,CB(g),0)
            if 'IME' not in c.value and 'IME' not in t.value: out.append((h,c.value,t.value,kids))
            return True
        if s.desk: u.EnumDesktopWindows(s.desk,CB(f),0)
        return out
    def frame(s,path,wait=3):
        if s.u32(MB) is None: return 'no mailbox'
        s.write(MB,struct.pack('<I',1)); t=time.time()
        while s.u32(MB)==1 and time.time()-t<wait: time.sleep(.01)
        st=s.u32(MB)
        if st!=2: s.write(MB,struct.pack('<I',0)); return f'no frame state={st} hr={s.u32(MB+0x1c)} presents={s.u32(MB+0x14)}'
        ptr,pitch,w,h=struct.unpack('<4I',s.read(MB+4,16)); d=s.read(ptr,pitch*h); s.write(MB,struct.pack('<I',0))
        im=np.frombuffer(d,np.uint8).reshape(h,pitch)[:,:w*4].reshape(h,w,4)[:,:,2::-1]; 
        if path is None: return im
        Image.fromarray(im).save(path); return f'{w}x{h} mean {im.mean():.1f} presents={s.u32(MB+0x14)}'
    def key(s,dik,hold=.12):
        for d in (0x80,0):
            h=s.u32(MB+0x84); s.write(MB+0x100+8*(h&63),struct.pack('<II',dik,d)); s.write(MB+0x84,struct.pack('<I',h+1)); time.sleep(hold)
    def scales(s,clear=True):
        d=s.read(MB+0x400,0xbf0); out=[]
        tab=s.u32(0x56d628); slots={s.u32(tab+0xc+4*i):i for i in range(4)} if tab else {}
        for i in range(0,len(d),16):
            f,sx,sy,n=struct.unpack('<IffI',d[i:i+16])
            if f: out.append((slots.get(f,hex(f)),round(sx,4),round(sy,4),n))
        if clear: s.write(MB+0x400,bytes(0xbf0))
        return sorted(out,key=str)
    def close(s):
        k.TerminateProcess(s.p.hp,0);k.WaitForSingleObject(s.p.hp,5000);k.CloseHandle(s.p.hp);k.CloseHandle(s.p.ht)
        if s.desk: u.CloseDesktop(s.desk)
if __name__=='__main__':
    SP=os.path.dirname(os.path.abspath(__file__)); g=Game(SP+'\\game\\'+sys.argv[1],SP+'\\game')
    try:
        for t in map(float,sys.argv[2:]):
            time.sleep(max(0,g.t0+t-time.time())); a=g.alive()
            if a is not True: print('exited',a,'by',t); break
            print(t,g.frame(f'{SP}\\shot_{int(t*10):04d}.png'),'text',g.read(0x562a7c,8),'langs',g.u32(0x8e66fc),g.windows(),flush=True)
    finally: g.close()
