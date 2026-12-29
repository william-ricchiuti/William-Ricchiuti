"""Everything drawn by hand, one letter per pixel. All original: no characters, icons or screens from a real game."""
from painter import C

P0={'h':'#2a1c1a','H':'#5a3826','s':'#e0a47c','S':'#b87454','e':'#20181c','y':'#c88a2c','Y':'#ecb84c','j':'#865420','J':'#5c3818','w':'#efe6d4','W':'#b8b0a4',
 'b':'#5c3424','B':'#8a5434','c':'#b47844','p':'#3a4a74','P':'#5470a0','q':'#242c4c','k':'#2c2024','K':'#5c4038',
 'm':'#8c98a8','M':'#c4d0d8','n':'#566274','N':'#333c4c','v':'#10202c','x':'#6cf0e0','r':'#d84c3c','R':'#ff8c6c','u':'#6c3c9c','U':'#9864c8','t':'#43246c','g':'#f0c850','G':'#a87c28','o':'#0c0a10','l':'#ffffff',
 'f':'#4c9c4c','F':'#7ccc6c','d':'#2c6438','a':'#e87c30','A':'#f8a858','z':'#8c3c18','i':'#58b0e8','I':'#a8e0fc'}
def sp(rows,flip=False):
    w=max(map(len,rows)); rows=[r.ljust(w,'.') for r in rows]
    return [r[::-1] for r in rows] if flip else rows
HERO_HEAD=["....hhhhhh......",
"..hhhHHHHhhh....",
".hhHHHHHHHhhh...",
".hHHHHhhhhhhh...",
".hhsshhhhhhhh...",
"..sssshHhhhhh...",
"..essssshShhh...",
".ssssssshShh....",
".sssssssSShh....",
"..sssssSSShh....",
"..SSsssSSSh.....",
"...ssSSSSS......",
"......SSSS......"]
HERO_BODY=["....WwwWSjj.....",
"...jYwWjYYyjj...",
"..jYYwjYYYyyyj..",
"..yYYjbYYyyyyj..",
".jyYYjbbyyyyyyj.",
".jyYyjybbyyjyyj.",
".jyYyjyybbyjyyj.",
".jyyyjyyybbjyyj.",
".jyyyjyyyybbyyj.",
"..jyyjyyyyBBByj.",
"..jyyyjjyBBBBcj.",
"...jyyyyjBcBBcB.",
"....jjyssBBBBcB.",
"...jyyjssBBBcBB.",
"...jyyyyyBBBBBB.",
"...jyyyyyybBBb..",
"...jjyyyyyyjjj..",
"....qppppqppq...",
"....qpPppqppq...",
"....qpPppqppq...",
"....qpPpqqppq...",
"....qpPpqqppq...",
"....qpPpq.qppq..",
"....qpPpq.qppq..",
"....qpppq.qppq..",
"....qpppq.qppq..",
"...qpppq...qpq..",
"...qpPpq...qppq.",
"...qpppq...qppq.",
"...qkkkq...kkkk.",
"..kKKkkk..kKkkk.",
".kKKkkkk.kKkkkkk",
".kkkkkkk.kkkkkkk"]
HERO=sp(HERO_HEAD)+sp(HERO_BODY)
HERO_BLINK=list(HERO); HERO_BLINK[6]="..Sssssshshhh...".replace('hshh','hShh')
ROBOT=sp(["..........rr..........",
".........rRRr.........",
".........rrrr.........",
"..........nn..........",
"......nmmmMMMmmn......",
"....nmmMMMMMMMMmmn....",
"...nmMMMMMMMMMMMmmn...",
"..NnmvvvvvvvvvvvvmnN..",
".NmnvvvvvvvvvvvvvvnmN.",
".NMnvvvxxvvvvxxvvvnMN.",
".NMnvvvxxvvvvxxvvvnMN.",
".NmnvvvxxvvvvxxvvvnmN.",
"..NnvvvvvvvvvvvvvvnN..",
"...nvvvvxxxxxxvvvvn...",
"...nmvvvvvvvvvvvvmn...",
"....nmmmmmmmmmmmmn....",
"......NnnnnnnnnN......",
"....tuuuUUggUUuuut....",
"..tuuUUUUuggUUUUuuut..",
".tuuUgUUUuuuuUUUgUuut.",
".tuUUUUUtnmmntUUUUUut.",
"tuuUUUUtnmMMmntUgUUuut",
"tuUUgUutnmMMmntuUUUUut",
"tuuUUutnnmmmmnntuUUuut",
"tuuuuutnnmmmmnntuuuuut",
".tuuutnnnmmmmnnntuuut."])
ROBOT_O=list(ROBOT); ROBOT_O[12]="..NnvvvvxxxxxxvvvvnN.."; ROBOT_O[13]="...nvvvvxvvvvxvvvvn..."; ROBOT_O[14]="...nmvvvxxxxxxvvvmn..."
ROBOT_B=list(ROBOT); ROBOT_B[9]=ROBOT_B[11]=".NMnvvvvvvvvvvvvvvnMN."; ROBOT_B[10]=".NMnvvxxxxvvxxxxvvnMN."
TABLE=sp(["....................................................",
"..tuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuuut..",
".tuUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUuut.",
"tuUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUut",
"gGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgGgG",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUuutuuUt",
"tuuuutuuuuutuuuuutuuuuutuuuuutuuuuutuuuuutuuuuutuuut",
"tuuuttuuuuttuuuuttuuuuttuuuuttuuuuttuuuuttuuuuttuutt",
".tttt.tttt..tttt..tttt..tttt..tttt..tttt..tttt..ttt."])
BALL=sp([".....iiii.....","...iiIIIIii...","..iIIllIIIIi..",".iIIllIIIIIIi.",".iIlIIIIiIIIi.","iIIIIIiiIIIiIi","iIIIIiIIIiIIIi",".iIIIIIiiIIIi.",".iiIIIIIIIIii.","..iiIIIIIIii..","...iiiiiiii...","....GggggG....","...GgggGGGG..."])
CURSOR=["o..........","oo.........","olo........","ollo.......","olllo......","ollllo.....","olllllo....","ollllllo...","olllllllo..","ollllllllo.","olllllooooo","ollollo....","olo.ollo...","oo..ollo...","....oo....."]
# inventory: his own projects
ICONS={
'Foxwright':["a..........a","aa........aa","azaaaaaaaaza","aaaaaaaaaaaa","aaaAaaaaAaaa","aaeeaaaaeeaa","aAAaaaaaaAAa",".wwwaaaawww.","..wwwaawww..","...wwooww...",".....ww....."],
'goal flag':["..kk........","..kkrrrr....","..kkrRRrrrrr","..kkrRRRrrrr","..kkrrRRrrr.","..kkrrrrrrrr","..kk...rrrrr","..kk........","..kk........","..kk....ll..",".GGGG...ll..","GGGGGGGGGG.."],
'Installory':["....cccc....","..ccYYYYcc..","ccYYYYYYYYcc","cBccYYYYccBb","cBBBccccBBbb","cBBBBBbBBBbb","cBBBBBbBBBFb","cBBBBBbBBFfb","cBBBBBbFBFbb",".ccBBBbFFbb.","...ccBbbb...",".....cb....."],
'Notes Backdrop':["I.....i....I",".i...i.i..i.","..i.i...ii..","...I.....I..","..i.i...i.i.",".i...i.i...i","i.....I....I",".i...i.i..i.","..i.i...ii..","...I.....I..","....i...i...",".....iIi...."],
'live camera':["............",".NNNNNNNN...","NmmmmmmmmN.N","NmMMMMMMmNNN","NmMrrMMMmNmN","NmMrrMMMmNmN","NmMMMMMMmNNN","NmmmmmmmmN.N",".NNNNNNNN...","....NN......","...NNNN.....","..NNNNNN...."],
'battery':["....MMMM....",".NNNNNNNNNN.",".NvvvvvvvvN.",".NvvvvvvvvN.",".NffffffffN.",".NfFFFFffdN.",".NfFFFFffdN.",".NffffffddN.",".NffffffddN.",".NfffffdddN.",".NNNNNNNNNN."],
'window tint':["NNNNNNNN....","NrRgFFFN....","NuuuuuuN....","NuluuuuNNNNN","NuuluuuNrRgN","NuluuuuNdddN","NuuuuuuNdlfN","NNNNNNNNddlN","...NdddddldN","...NdddddddN","...NNNNNNNNN"],
'toolbox':["....NNNN....","...N....N...","...N....N...",".rrrrrrrrrr.","rRRRRRRRRrrr","rrrrrrrrrrrr","NNNNNggNNNNN","rrrrrggrrrrr","rrrrrrrrrrrz","rrrrrrrrrrzz","zzzzzzzzzzzz"],
'crescent moon':["....gggg....","..gggg......",".ggYg.......",".gYg........","gYYg........","gYYg........","gYYgg......g","gYYYgg....gg",".gYYYggggggG",".ggYYYYYggG.","..ggggggGG..","....GGGG...."],
'beignet':["............","...llllll...","..lwlwllwl..",".lwllwllllc.",".clwllwlwlc.","cYclllwllccj","cYYcccccccjj","cYYYYYYYccjj",".ccYYYcccjj.","..jjjjjjjj..","IIIIIIIIIIII",".iiiiiiiiii."]}
def blit(a,rows,x,y,pal,tint=None,remap=None,flip=False):
    """tint: function(colour)->colour so sprites sit in the scene light."""
    if flip: rows=[r[::-1] for r in rows]
    H_,W_=a.shape; cache={}
    for j,r in enumerate(rows):
        if not 0<=y+j<H_: continue
        for i,c in enumerate(r):
            if c=='.' or not 0<=x+i<W_: continue
            if c not in cache:
                col=C((remap or {}).get(c,P0[c])); cache[c]=pal.add(tint(col,c) if tint else col)
            a[y+j,x+i]=cache[c]
LAN=["..ooo..",".ooooo.","oogggoo",".oGlgo.",".ogggo.",".ogGgo.","..ogo..","..ooo.."]
UMB=["..............o..............","...........rrrRrrr...........","........rrrRRRRRrrrrr........","......rrRRRrRRRRrrRrrrr......","....rrRRRrrRRRRrrrrRrrrrr....","...rRRRrrrRRRRRrrrrrRrrrrr...","..rRRRrrrrRRRRrrrrrrrRrrrrr..",".rRRrrrrrRRRRRrrrrrrrrRrrrrr.",".rrrr.rrrrr.rrrrrr.rrrrr.rrr.","..r.....r.....r.....r.....r.."]
