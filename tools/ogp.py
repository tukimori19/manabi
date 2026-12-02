import sys
from PIL import Image, ImageDraw, ImageFont
out, title, sub = sys.argv[1], sys.argv[2], sys.argv[3]
W,H=1200,630
img=Image.new("RGB",(W,H),"#fdf8ee"); d=ImageDraw.Draw(img)
d.rounded_rectangle((40,40,W-40,H-40),40,fill="#ffffff",outline="#4f9a5a",width=8)
f="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
ft=ImageFont.truetype(f,96,index=0); fs=ImageFont.truetype(f,44,index=0); fb=ImageFont.truetype(f,36,index=0)
def c(t,y,font,fill):
    w=d.textlength(t,font=font); d.text(((W-w)/2,y),t,font=font,fill=fill)
sz=96
while d.textlength(title,font=ft)>W-160:
    sz-=4; ft=ImageFont.truetype(f,sz,index=0)
c(title,200+(96-sz)//2,ft,"#2f3a2f"); c(sub,340,fs,"#e9724c"); c("まなびの森",470,fb,"#4f9a5a")
img.save(out)
