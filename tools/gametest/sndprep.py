import sys,json,os; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/../..')
import numpy as np; from pathlib import Path
from rotk import audio
S=Path(__file__).resolve().parent; L=S.parent.parent/'localization'; D=S/'out/sounds'
def tone(i,rate,sec): t=np.arange(int(rate*sec))/rate; return ((np.sin(t*2*np.pi*(300+17*i))*6000)+np.random.default_rng(i).normal(0,300,len(t))).astype(np.int16)[None]
if __name__=='__main__':
    (D/'globscen').mkdir(parents=True,exist_ok=True); (D/'hel01').mkdir(exist_ok=True)
    for i in range(63): audio.write_wav(D/'globscen'/f'sample_{i:02}.wav',tone(i,22050,3),22050)
    (D/'fro03').mkdir(exist_ok=True)
    for i in range(28): audio.write_wav(D/'fro03'/f'sample_{i:02}.wav',tone(200+i,22050,2),22050)
    for i in range(37): audio.write_wav(D/'hel01'/f'sample_{i:02}.wav',tone(100+i,22050,2),22050)
    p=json.load(open(L/'project_cze.json',encoding='utf8'))
    for l in p['languages']: l['menu'],l['levels']=str(L/l['menu']),str(L/l['levels'])
    for i,f in enumerate(p['fonts']):
        if isinstance(f,str): p['fonts'][i]=str(L/f) if '/' in f else f
        elif '/' in f['file']: f['file']=str(L/f['file'])
    p['images']={k:str(L/v) for k,v in p.get('images',{}).items()}; p['sounds']=str(D); json.dump(p,open(S/'out/project_snd.json','w',encoding='utf8'))
