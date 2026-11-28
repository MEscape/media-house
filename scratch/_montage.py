import sys,glob
from PIL import Image
fs=sys.argv[2:]; ims=[Image.open(f) for f in fs]
w,h=ims[0].size; cols=2; rows=(len(ims)+1)//2
W=Image.new('RGB',(w*cols,h*rows))
for i,im in enumerate(ims): W.paste(im,((i%cols)*w,(i//cols)*h))
W.save(sys.argv[1])
