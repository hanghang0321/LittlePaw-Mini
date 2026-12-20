"""Monoline frame notes. These strokes never enter the assembly area."""
abc={
 'A':'000416364440 0242','B':'00063645443303 3342413000','C':'4536160501103041',
 'D':'00062645413000','E':'46060040 0333','F':'000646 0333','G':'45361605011030414222',
 'H':'0006 4640 0343','I':'0646 2620 0040',
 'J':'0646 3631201001','K':'0600 0246 1340','L':'060040','M':'0006234640',
 'N':'00064046','O':'103041453616050110','P':'00063645443303','R':'00063645443303 1340',
 'S':'453616050413334241301001','T':'0646 2620','U':'060110304146','V':'062046',
 'W':'0600234046','X':'0640 0046','Y':'062346 2320','Z':'06460040',
 '0':'103041453616050110 0145','1':'052620 0040','2':'05163645440040',
 '3':'063645443313 3342413000','4':'3630 360242','5':'4606033342413000',
 '6':'46360501103041423303','7':'064620','8':'13334445361605041302011030414233','9':'43130405163645413000',
 '-':'0343','+':'0343 2521','/':'0046','.':'2021'}
def artwork(b,path):
 result='G04 ASSEMBLY SEQUENCE AND POLARITY REFERENCE ON FRAME*\n'
 def label(s,x,y,h,d=204):
  nonlocal result
  result+=f'D{d}*\n'
  base=-(6*len(s)-2)/2
  for i,c in enumerate(s):
   if c==' ':continue
   for row in abc[c].split():
    nodes=[]
    for k in range(0,len(row),2):
     dx,dy=map(int,row[k:k+2])
     nodes.append((x+(-1 if b else 1)*(base+i*6+dx)*h/6,y+(dy-3)*h/6))
    result+=path(nodes)
 def chevron(x,y):
  nonlocal result
  result+='D205*\n'+path([(x-.92,y-.54),(x,y+.46),(x+.92,y-.54)])
 label('MINI  M1',40,72.2,3.,205)
 label('ANT',40,67.46,1.6)
 chevron(35,67.46);chevron(45,67.46)
 label('B  1  FIRST'if b else'F  2  LAST',40,16.5,1.84,205)
 label('J1   1+  2T  3-' if b else'USB-C    5V',40,11.8,1.7)
 label('H3   1-  2+'if b else'4L   1.20 MM',40,7.3,1.7)
 for x in (13,67):
  for y in (47.8,40.3):
   side=1 if x<40 else-1
   result+='D204*\n'+path([(x+side*4,y),(x+side*10,y)])
   result+=path([(x+side*8.8,y+.97),(x+side*10,y),(x+side*8.8,y-.97)])
   label('TAB',x,y,1.46)
 return result

