"""Save file of the test copy (its folder is "... (tm) Test", never the one of the player)."""
import os,shutil,struct,sys
from pathlib import Path
first=Path.home()/"Documents/LOTR The Return of the King (tm) Test"; first.mkdir(parents=True,exist_ok=True)
folder=first.with_name(first.name[:-4]+os.environ.get("ROTK_SAVES","Test"))  # "Tes2" for the second game that run.py starts
if folder!=first:
    folder.mkdir(exist_ok=True)
    if (first/"ROTK.ini").exists(): shutil.copy2(first/"ROTK.ini",folder)
def crc(d):
    r=~int.from_bytes(d[:4],'big')&0xffffffff
    for b in d[4:]:
        for i in range(7,-1,-1):
            t=r>>31; r=(r<<1&0xffffffff)^(b>>i&1)
            if t: r^=0x4c11db7
    return ~r&0xffffffff
done=int(sys.argv[1],16); p=bytearray(0x988)
for h in range(9):
    o=0x244+h*0x3c; struct.pack_into('<2I',p,o,done,done); struct.pack_into('<I',p,o+0x18,int(sys.argv[2]))
for a in sys.argv[3:]:
    k,v=a.split('=')
    for h in range(9): struct.pack_into('<I',p,0x244+h*0x3c+int(k,16),int(v,16))
struct.pack_into('<f',p,0x1c,24500.0)
slots=(struct.pack('<I',1)+p)+bytes(0x98c*9)
h=struct.pack('<5I',0x5f9c,10,0x98c,1,crc(slots)).ljust(0x20,b'\0')
f=struct.pack('<I',crc(h))+h+slots; assert len(f)==0x5f9c
open(folder/'rotkgame1.sav','wb').write(f)
