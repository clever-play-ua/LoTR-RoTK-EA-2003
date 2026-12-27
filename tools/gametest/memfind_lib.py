import sys,struct,ctypes as C,ctypes.wintypes as W,subprocess,re
k=C.WinDLL('kernel32',use_last_error=True); k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_ulonglong,C.c_void_p,C.c_size_t,C.c_void_p]; k.VirtualQueryEx.argtypes=[W.HANDLE,C.c_ulonglong,C.c_void_p,C.c_size_t]
class MBI(C.Structure): _fields_=[('b',C.c_ulonglong),('ab',C.c_ulonglong),('ap',W.DWORD),('x',W.DWORD),('rs',C.c_ulonglong),('st',W.DWORD),('pr',W.DWORD),('ty',W.DWORD),('y',W.DWORD)]

def read(h,a,n):
    b=C.create_string_buffer(n); r=C.c_size_t(); k.ReadProcessMemory(h,a,b,n,C.byref(r)); return b.raw[:r.value]
def regions(h):
    p=0; m=MBI()
    while p<0xffff0000 and k.VirtualQueryEx(h,p,C.byref(m),C.sizeof(m)):
        if m.st==0x1000 and not m.pr&0x101: yield m.b,m.rs
        p=m.b+m.rs
def find(h,pat,lim=20):
    r=[]
    for b,n in regions(h):
        if n>200<<20: continue
        d=read(h,b,n); i=d.find(pat)
        while i>=0 and len(r)<lim: r.append(b+i); i=d.find(pat,i+1)
    return r
