"""Test copy of the exe: windowed device, own save folder, back-buffer grabber. Never written to the real game."""
import struct,sys,keystone
IB=0x400000
MB=0x9c9000   # mailbox page: +0 request, +4 pixel ptr, +8 pitch, +0xc w, +0x10 h, +0x14 frame counter, +0x18 surface, +0x1c hr
def make(exe):
    b=bytearray(exe)
    pe=struct.unpack_from('<I',b,0x3c)[0]; n=struct.unpack_from('<H',b,pe+6)[0]; t=pe+24+struct.unpack_from('<H',b,pe+20)[0]
    old='(tm) Data'.encode('utf-16le'); assert b.count(old)==1; i=b.find(old); b[i:i+len(old)]='(tm) Test'.encode('utf-16le')
    old=b'EA LotR: RotK\0'; assert b.count(old)==1; i=b.find(old); b[i:i+len(old)]=b'EA LotR: Tes1\0'  # mutex: lets the game of the player run too
    img=struct.unpack_from('<I',b,pe+0x50)[0]; rva=0x5c8000
    if img<rva: # unpatched exe: fill the hole so section addresses stay the same
        struct.pack_into('<I',b,pe+0x50,rva)
        # stretch the last section's virtual size
        struct.pack_into('<I',b,t+40*(n-1)+8,rva-struct.unpack_from('<I',b,t+40*(n-1)+12)[0])
    code=f"""
create:
 mov dword ptr [0x5c2338], 1
 mov dword ptr [0x5c2348], 0
 mov dword ptr [0x5c234c], 0
 mov dword ptr [0x5c2324], 0x16
 push 0x5c2364
 jmp 0x4a594f
present:
 pushad
 inc dword ptr [{MB+0x14:#x}]
 mov byte ptr [0x8cb234], 1
 mov byte ptr [0x8cb23c], 1
 cmp dword ptr [{MB:#x}], 1
 jne pdone
 mov esi, dword ptr [0x5c2364]
 mov edi, dword ptr [esi]
 push {MB+0x40:#x}
 push 0
 push 0
 push esi
 call dword ptr [edi+0x40]
 mov dword ptr [{MB+0x1c:#x}], eax
 test eax, eax
 jnz pfail
 cmp dword ptr [{MB+0x18:#x}], 0
 jne have
 push {MB+0x18:#x}
 push dword ptr [0x5c2324]
 push dword ptr [0x5c2320]
 push dword ptr [0x5c231c]
 push esi
 call dword ptr [edi+0x6c]
 mov dword ptr [{MB+0x1c:#x}], eax
 test eax, eax
 jnz prel
have:
 push 0
 push dword ptr [{MB+0x18:#x}]
 push 0
 push 0
 push dword ptr [{MB+0x40:#x}]
 push esi
 call dword ptr [edi+0x70]
 mov dword ptr [{MB+0x1c:#x}], eax
 mov eax, dword ptr [{MB+0x18:#x}]
 mov ecx, dword ptr [eax]
 push 0x10
 push 0
 push {MB+0x44:#x}
 push eax
 call dword ptr [ecx+0x24]
 mov eax, dword ptr [{MB+0x44:#x}]
 mov dword ptr [{MB+8:#x}], eax
 mov eax, dword ptr [{MB+0x48:#x}]
 mov dword ptr [{MB+4:#x}], eax
 mov eax, dword ptr [0x5c231c]
 mov dword ptr [{MB+0xc:#x}], eax
 mov eax, dword ptr [0x5c2320]
 mov dword ptr [{MB+0x10:#x}], eax
 mov dword ptr [{MB:#x}], 2
wait:
 pause
 cmp dword ptr [{MB:#x}], 2
 je wait
 mov eax, dword ptr [{MB+0x18:#x}]
 mov ecx, dword ptr [eax]
 push eax
 call dword ptr [ecx+0x28]
prel:
 mov eax, dword ptr [{MB+0x40:#x}]
 mov ecx, dword ptr [eax]
 push eax
 call dword ptr [ecx+8]
 jmp pdone
pfail:
 mov dword ptr [{MB:#x}], 3
pdone:
 popad
 mov eax, dword ptr [0x5c2364]
 jmp 0x4a5669
keys:
 cmp edi, dword ptr [0x8cb230]
 jne kreal
 mov eax, dword ptr [{MB+0x80:#x}]
 cmp eax, dword ptr [{MB+0x84:#x}]
 je kreal
 and eax, 63
 mov ecx, dword ptr [esp+8]
 mov edx, dword ptr [eax*8+{MB+0x100:#x}]
 mov dword ptr [ecx], edx
 mov edx, dword ptr [eax*8+{MB+0x104:#x}]
 mov dword ptr [ecx+4], edx
 mov eax, dword ptr [0x7ffe0320]
 mul dword ptr [0x7ffe0004]
 shrd eax, edx, 24
 mov dword ptr [ecx+8], eax
 mov dword ptr [ecx+0xc], 1
 mov ecx, dword ptr [esp+0xc]
 mov dword ptr [ecx], 1
 inc dword ptr [{MB+0x80:#x}]
 add esp, 0x14
 xor eax, eax
 jmp kdone
kreal:
 mov ecx, dword ptr [esp+0xc]
 mov dword ptr [{MB+0x88:#x}], ecx
 mov edx, dword ptr [edi]
 call dword ptr [edx+0x28]
 mov dword ptr [{MB+0x8c:#x}], eax
 test eax, eax
 jns kdone
 mov ecx, dword ptr [{MB+0x88:#x}]
 mov dword ptr [ecx], 0
 xor eax, eax
kdone:
 mov edx, dword ptr [esp+0x20]
 jmp 0x4b0f17
quad:
 pushad
 mov eax, dword ptr [esp+0x24]
 mov ecx, dword ptr [esp+0x3c]
 mov edx, dword ptr [esp+0x40]
 mov esi, {MB+0x400:#x}
qnext:
 cmp dword ptr [esi], 0
 je qnew
 cmp dword ptr [esi], eax
 jne qskip
 cmp dword ptr [esi+4], ecx
 jne qskip
 cmp dword ptr [esi+8], edx
 je qhit
qskip:
 add esi, 0x10
 cmp esi, {MB+0xff0:#x}
 jb qnext
 jmp qout
qnew:
 mov dword ptr [esi], eax
 mov dword ptr [esi+4], ecx
 mov dword ptr [esi+8], edx
qhit:
 inc dword ptr [esi+0xc]
qout:
 popad
 sub esp, 8
 fld dword ptr [esp+0x24]
 jmp 0x49cc57
trace:
 mov eax, dword ptr [0x8cb22c]
 mov dword ptr [{MB+0x90:#x}], eax
 mov eax, dword ptr [0x8cb230]
 mov dword ptr [{MB+0x94:#x}], eax
 mov eax, dword ptr [0x8cb238]
 mov dword ptr [{MB+0x98:#x}], eax
 inc dword ptr [{MB+0x9c:#x}]
 jmp 0x4b13f0
.long create, present, keys, quad, trace
"""
    va=IB+rva
    o=bytes(keystone.Ks(keystone.KS_ARCH_X86,keystone.KS_MODE_32).asm('\n'.join(l for l in code.splitlines() if l.strip()),va)[0])
    cr,pr,ky,qu,tr=struct.unpack('<5I',o[-20:]); sec=o[:-20].ljust(0x3000,b'\0'); assert len(o)<0x1000
    h=t+40*n; b[h:h+40]=b'.test\0\0\0'+struct.pack('<IIIIIIHHI',0x3000,rva,0x3000,len(b),0,0,0,0,0xE0000020)
    struct.pack_into('<H',b,pe+6,n+1); struct.pack_into('<I',b,pe+0x50,rva+0x3000); b+=sec
    for va_,tg,orig in ((0x4a594a,cr,'6864235c00'),(0x4a5664,pr,'a164235c00'),(0x4b0f10,ky,'ff52288b54'),(0x49cc50,qu,'83ec08d944')):
        a=va_-IB; assert b[a:a+5].hex()==orig,(hex(va_),b[a:a+5].hex()); b[a:a+5]=b'\xe9'+struct.pack('<i',tg-va_-5)
    b[0xb242f:0xb2433]=struct.pack('<i',tr-0x4b2433)
    for at,old in ((0xb1575,'0f9dc0'),(0xb0304,'0f9dc0')):  # acquired even without focus
        assert b[at:at+3].hex()==old; b[at:at+3]=b'\xb0\x01\x90'
    assert b[0xb1555:0xb1557]==b'\x7d\x03' or b[0xb1555:0xb1557]==b'\x7d\x05',b[0xb1555:0xb1557].hex(); b[0xb1555]=0xeb  # keyboard works without focus
    return bytes(b)
if __name__=='__main__':
    open(sys.argv[2],'wb').write(make(open(sys.argv[1],'rb').read())); print('ok')
