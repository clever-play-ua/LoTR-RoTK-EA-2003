"""do the replaced short sounds get into the memory of the game, and does it keep running?"""
import sys,subprocess; sys.argv=['tour.py','SND']
import tour,memfind_lib as m
from gamerun import Game
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/../..'); from rotk import scw,audio
SP=tour.SP
subprocess.run([sys.executable,SP+'/mksave.py',*tour.ROUTES['save_level'].split()],check=True)
g=Game(f'{SP}\\game\\ROTK_ua.exe',SP+'\\game')
def look(file,what):
    s=audio.Samples(scw.Scw.load(f'{SP}/game/{file}')); n=0; full=0
    for i in range(len(s)):
        d=s.sounds[i]; full+=bool(m.find(g.p.hp,d[-400:-300],1)); n+=bool(m.find(g.p.hp,d[1000:1100],1))
        if i>=9: break
    print(what,'first 10 sounds in memory:',n,'with their end:',full,'alive',g.alive(),flush=True)
try:
    tour.run('level0',g); look('Data/Game/GlobScen.scw','menu: shared sounds'); look('Data/Game/fro/fro03.scw','menu: own sounds')
    tour.run('level1',g); look('Data/Game/hel/hel01.scw','level: own sounds'); look('Data/Game/GlobScen.scw','level: shared sounds') 
finally: g.close()
