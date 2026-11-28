import sys,glob
from PIL import Image
fs=sorted(glob.glob(sys.argv[1]+'/t-*.png'))[:24]
W=Image.new('RGB',(1500,700),(60,60,60)); x=y=0
for f in fs:
    im=Image.open(f); im.thumbnail((240,110))
    if x+im.width>1500: x=0;y+=120
    W.paste(im,(x,y),im); x+=im.width+10
W.save(sys.argv[2])
