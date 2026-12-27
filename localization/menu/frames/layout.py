# places on a 1280x720 screen; the drawing is K times larger with (OX,OY) at its corner
K=3.2; OX,OY=147,487   # canvas 1536x1024 -> 480x320 px of the screen
P=(215,647,43)          # portrait: centre, inner radius
D=(549,626,35,18)       # combo dial: centre, outer and inner radius
B=(262,612,509,624)     # experience, fills from the right to the left
G=(262,640,488,651)     # health, fills from the left to the right
def t(x,y): return ((x-OX)*K,(y-OY)*K)
