"""tour.py TAG [exe]: all screens of the game on the hidden desktop, pictures in out/TAG/NAME.jpg, log in out/TAG/log.txt. Use run.py"""
import sys,os,time,subprocess
import numpy as np
from PIL import Image
from gamerun import Game,MB
from nav_keys import K
SP=os.path.dirname(os.path.abspath(__file__)); TAG=sys.argv[1]; EXE=sys.argv[2] if len(sys.argv)>2 else 'ROTK_ua.exe'
OUT=f'{SP}/out/{TAG}'; os.makedirs(OUT,exist_ok=True); LOG=open(OUT+'/log.txt','a',buffering=1,encoding='utf8'); SC=open(OUT+'/scales.txt','a',buffering=1)
ROUTES=dict(l.split(':',1) for l in open(SP+'/routes.txt',encoding='utf8').read().replace('\\\n',' ').splitlines() if ':' in l and l[0]!='#')
def near(g,ref):
    im=g.frame(None)
    if isinstance(im,str): return 999
    im=np.asarray(Image.fromarray(im.copy()).resize((160,90),Image.BOX),int)[42:70,75:]
    return abs(im-np.asarray(Image.open(f'{SP}/ref/{ref}.png').convert('RGB'),int)[42:70,75:]).mean()
def run(name,g):
    for a in ROUTES[name].split():
        if a[0]=='~':  # press enter until the picture ref/NAME.png is there
            for i in range(24):
                if time.time()-g.t0>60 and not g.u32(MB+0x14):  # nothing drawn yet: a message box?
                    print(name,'NOT STARTED',[w[3] for w in g.windows() if w[1]=='#32770'],file=LOG); raise SystemExit(f'{TAG} {name}: the game does not start')
                if any(near(g,a[1:])<9 or time.sleep(.5) for _ in range(10)): break
                g.key(K['enter'])
            else: print(name,a,'NOT FOUND',file=LOG); raise SystemExit(f'{TAG} {name}: {a} not found')
            time.sleep(1.5); continue
        if a=='text':  # wait until the game draws text
            for i in range(180):
                g.scales(); time.sleep(.4)
                if g.scales(): break
            else: print(name,'NO TEXT',file=LOG); raise SystemExit(f'{TAG} {name}: no text')
            time.sleep(1); continue
        if a[0]=='@':
            g.scales(); time.sleep(.15); print(a,g.scales(),file=SC)
            im=g.frame(None)
            if isinstance(im,str): print(name,a,im,file=LOG); continue
            im=Image.fromarray(im.copy()); im.resize((1280,720),Image.LANCZOS).save(f'{OUT}/{a[1:]}.jpg',quality=88)
        elif a[:5]=='mode=':  # enter until the menu screen number is this
            for i in range(7):  # also answers "yes" to the question about saving
                if g.u32(0x562ac0)==int(a[5:]): break
                for k,w in (('enter',2.5),('up',.5),('enter',3.5)):
                    g.key(K[k]); time.sleep(w)
                    if g.u32(0x562ac0)==int(a[5:]): break
            else: print(name,a,'NOT REACHED',g.u32(0x562ac0),file=LOG)
            time.sleep(2)
        elif a[:2]=='w=': _,ad,h=a.split('='); g.write(int(ad,16),bytes.fromhex(h))
        elif a in K: g.key(K[a])
        elif '*' in a: k,n=a.split('*'); [(g.key(K[k]),time.sleep(.35)) for _ in range(int(n))]
        else: time.sleep(float(a))
        if g.alive() is not True: print(name,'EXITED',g.alive(),'at',a,file=LOG); raise SystemExit(f'{TAG} {name}: game exited at {a}')
if __name__=='__main__':
    for name in (sys.argv[3].split(',') if len(sys.argv)>3 else ROUTES):
        if name[:5]=='save_': continue
        t=time.time()
        subprocess.run([sys.executable,SP+'/mksave.py',*ROUTES.get('save_'+name,'1 0 18=41000000 8=15 c=0').split()],check=True)
        g=Game(f'{SP}\\game\\{EXE}',SP+'\\game')
        try: run(name,g); print(name,'ok %.0f s'%(time.time()-t),file=LOG)
        finally: g.close()
    print(TAG,'done'); 
