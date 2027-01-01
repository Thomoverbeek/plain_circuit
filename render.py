import sys, math, json, subprocess, os, numpy as np, skia
W,H,FPS=1080,1920,30
BG=(11,13,16);WHITE=(245,247,250);CYAN=(0,229,255);MAG=(255,61,203);GREY=(138,147,160);DIM=(58,64,72)
FD=os.path.join(os.path.dirname(os.path.abspath(__file__)),'fonts','Inter-%s.otf')
_tf={}
BRAND='GLOWCUIT'
def font(w,s):
    if w not in _tf: _tf[w]=skia.Typeface.MakeFromFile(FD%w)
    return skia.Font(_tf[w],s)
def col(c,a=1.0): return skia.Color4f(c[0]/255,c[1]/255,c[2]/255,max(0,min(1,a)))
def P(c,a=1,fill=True,sw=3,glow=0):
    p=skia.Paint(AntiAlias=True,Color4f=col(c,a))
    p.setStyle(skia.Paint.kFill_Style if fill else skia.Paint.kStroke_Style)
    if not fill: p.setStrokeWidth(sw); p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    if glow: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,glow))
    return p
def ss(x): x=max(0,min(1,x)); return x*x*(3-2*x)
def clamp(x,a=0,b=1): return max(a,min(b,x))
def text(cv,s,x,y,w,size,c,a=1,align='c',glow=0,spacing=0):
    f=font(w,size)
    if spacing: s=s  # spacing unused
    wd=f.measureText(s)
    if align=='c': x-=wd/2
    elif align=='r': x-=wd
    if glow: cv.drawString(s,x,y,f,P(c,a*0.8,glow=glow))
    cv.drawString(s,x,y,f,P(c,a))
    return wd

# ---------- timing ----------
ENDS=[2.23,5.04,11.16,15.32,20.99,23.29,29.99,33.52,37.67,40.19,44.5,49.9]
SENT=[("hook","Your phone has no idea where you are!"),("hook","It figures it out with a stopwatch."),
("sats","About twenty thousand kilometers above you, GPS satellites keep shouting the same message:"),
("sats","this is where I am, and this is exactly what time it is."),
("clock","Their atomic clocks are so precise that every message carries the exact moment it was sent."),
("clock","Your phone just notes when it arrives."),
("dist","The signal travels at the speed of light, so even a delay of less than a tenth of a second turns straight into distance."),
("circles","One satellite says you're somewhere on a giant ball."),
("circles","Three satellites cross those balls, and you're a single point on the map."),
("fourth","But your phone's clock isn't atomic."),
("fourth","So it listens to a fourth satellite to fix its own timing error."),
("outro","That's GPS: a stopwatch, the speed of light, and four voices from the sky.")]
SCENE_T={"hook":(0,5.04),"sats":(5.04,15.32),"clock":(15.32,23.29),"dist":(23.29,29.99),"circles":(29.99,37.67),"fourth":(37.67,44.5),"outro":(44.5,52.0)}
DUR=52.0
TOPIC='gps';SCENE_DEF={}
JOB=os.environ.get('PC_JOB')
_j=json.load(open(os.path.join(JOB,'script.json'))) if JOB else None
if _j and 'duration' in _j:
    SENT=[(x['scene'],x['text']) for x in _j['sentences']];ENDS=[x['end'] for x in _j['sentences']]
    SCENE_T={k:tuple(v) for k,v in _j['scenes'].items()};DUR=_j['duration'];TOPIC=_j.get('topic','gps')
    for _x in _j['sentences']: SCENE_DEF.setdefault(_x['scene'],_x)
WORDS=[]  # (word,start,end)
for i,(sc,tx) in enumerate(SENT):
    s=0.05 if i==0 else ENDS[i-1]+0.2
    e=ENDS[i]-0.18
    ws=tx.split(); L=[len(w)+2 for w in ws]; tot=sum(L); t=s
    for w,l in zip(ws,L):
        d=(e-s)*l/tot; WORDS.append((w,t,t+d)); t+=d
def chunks():
    out=[];cur=[]
    f=font('Bold',64)
    for w in WORDS:
        trial=cur+[w]
        wd=f.measureText(" ".join(x[0] for x in trial))
        if cur and (len(trial)>4 or wd>900 or cur[-1][0][-1] in '.!:,'):
            out.append(cur);cur=[w]
        else: cur=trial
    if cur: out.append(cur)
    return out
CH=chunks()
def scene_at(t):
    for k,(a,b) in SCENE_T.items():
        if a<=t<b: return k,t-a,(t-a)/(b-a)
    return "outro",t-44.5,1.0

# ---------- globe ----------
LAND=np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),'land.npy'))
LAT=np.radians(LAND[:,0]);LON=np.radians(LAND[:,1])
MK=(math.radians(52),math.radians(5))
KEYS=[(0,540,670,300,1.0),(5,540,670,295,1.0),(15,540,670,285,0.9),(23.3,540,670,290,1.0),(29.5,540,670,285,0.2),(37.5,540,670,285,0.2),(44.5,540,660,300,0.4),(52,540,660,300,0.4)]
def cam(t):
    for i in range(len(KEYS)-1):
        a,b=KEYS[i],KEYS[i+1]
        if a[0]<=t<=b[0]:
            u=ss((t-a[0])/(b[0]-a[0])); return tuple(a[j]+(b[j]-a[j])*u for j in range(1,5))
    return KEYS[-1][1:]
TILT=math.radians(22)
def proj(X,Y,Z,cx,cy,R):
    Y2=Y*math.cos(TILT)-Z*math.sin(TILT) if np.isscalar(Y) else Y*np.cos(TILT)-Z*np.sin(TILT)
    Z2=Y*math.sin(TILT)+Z*math.cos(TILT) if np.isscalar(Y) else Y*np.sin(TILT)+Z*np.cos(TILT)
    return cx+R*X,cy-R*Y2,Z2
def lon0(t): return math.radians(5+75*math.exp(-t/2.6)+4*math.sin(t*0.35))
def globe_pts(t,cx,cy,R):
    lo=LON-lon0(t)
    X=np.cos(LAT)*np.sin(lo);Y=np.sin(LAT);Z=np.cos(LAT)*np.cos(lo)
    return proj(X,Y,Z,cx,cy,R)
def marker_xy(t,cx,cy,R):
    lo=MK[1]-lon0(t)
    return proj(math.cos(MK[0])*math.sin(lo),math.sin(MK[0]),math.cos(MK[0])*math.cos(lo),cx,cy,R)
def sat_pos(t,k,cx,cy,R):
    inc=[math.radians(62),math.radians(-48),math.radians(20)][k%3]
    rot=[0,1.9,3.9][k%3]
    th=t*[0.55,0.42,0.5][k%3]+[0.6,2.4,4.4][k%3]
    r=1.42
    x=r*math.cos(th);yy=r*math.sin(th)
    X=x*math.cos(rot)-yy*math.cos(inc)*math.sin(rot)
    Y=yy*math.cos(inc)*math.cos(rot)+x*math.sin(rot)*0.0
    # simple inclined ring: rotate ring plane about view axis
    px=r*math.cos(th);py=r*math.sin(th)*math.cos(inc);pz=r*math.sin(th)*math.sin(inc)
    X=px*math.cos(rot)-py*math.sin(rot);Y=px*math.sin(rot)+py*math.cos(rot);Z=pz
    return proj(X,Y,Z,cx,cy,R)
def ring_pts(k,cx,cy,R,n=90):
    inc=[math.radians(62),math.radians(-48),math.radians(20)][k%3];rot=[0,1.9,3.9][k%3]
    out=[]
    for i in range(n+1):
        th=2*math.pi*i/n;r=1.42
        px=r*math.cos(th);py=r*math.sin(th)*math.cos(inc);pz=r*math.sin(th)*math.sin(inc)
        X=px*math.cos(rot)-py*math.sin(rot);Y=px*math.sin(rot)+py*math.cos(rot)
        out.append(proj(X,Y,pz,cx,cy,R))
    return out
def draw_sat(cv,x,y,s,a=1,ang=0):
    cv.save();cv.translate(x,y);cv.rotate(ang);cv.scale(s,s)
    for sd in (-1,1):
        r=skia.Rect.MakeXYWH(sd*13-(0 if sd>0 else 20),-5,20,10)
        cv.drawRect(r,P(BG,a));cv.drawRect(r,P(CYAN,a,False,1.6/ s*1.0))
    body=skia.Rect.MakeXYWH(-11,-8,22,16)
    cv.drawRoundRect(body,3,3,P(BG,a));cv.drawRoundRect(body,3,3,P(WHITE,a,False,2/s))
    cv.drawCircle(0,0,2.6,P(MAG,a))
    cv.restore()
def draw_globe(cv,t,cx,cy,R,alpha):
    if alpha<=0.01: return
    cv.drawCircle(cx,cy,R*1.1,P(CYAN,0.10*alpha,glow=R*0.18))
    cv.drawCircle(cx,cy,R,P(BG,1))
    cv.drawCircle(cx,cy,R,P((0,229,255),0.55*alpha,False,2.2))
    sx,sy,z=globe_pts(t,cx,cy,R)
    m=z>0.02
    for lo,hi,a in ((0.02,0.25,0.18),(0.25,0.55,0.38),(0.55,1.1,0.75)):
        mm=m&(z>=lo)&(z<hi)
        if mm.any():
            pts=[skia.Point(float(a_),float(b_)) for a_,b_ in zip(sx[mm],sy[mm])]
            p=P(CYAN,a*alpha,False,R*0.0115*2+1.6);cv.drawPoints(skia.Canvas.kPoints_PointMode,pts,p)

# ---------- Pip ----------
def draw_pip(cv,t,pose):
    s=3.2;bob=math.sin(t*3)*2.5
    cv.save();cv.translate(540,1045+bob);cv.scale(s,s)
    def sh(fn,c=WHITE,sw=2.1):
        fn(P(BG,1));fn(P(CYAN,0.55,False,sw+1.5,glow=3));fn(P(c,1,False,sw))
    ang=pose.get('arm',(0.6,-0.6))
    for sd,a in ((-1,ang[0]),(1,ang[1])):
        ex=sd*(25+30*math.cos(a));ey=66+30*math.sin(a)*-1+14
        ln=skia.Path();ln.moveTo(sd*25,68);ln.lineTo(ex,ey)
        cv.drawPath(ln,P(CYAN,0.5,False,5,glow=3));cv.drawPath(ln,P(WHITE,1,False,2.6))
        cv.drawCircle(ex,ey,4,P(BG,1));cv.drawCircle(ex,ey,4,P(WHITE,1,False,2))
    torso=skia.Rect.MakeXYWH(-25,58,50,46)
    sh(lambda p:cv.drawRoundRect(torso,10,10,p))
    cv.drawCircle(0,80,7+1.2*math.sin(t*5),P(CYAN,0.9,glow=2));cv.drawCircle(0,80,4,P(CYAN,1))
    neck=skia.Rect.MakeXYWH(-6,50,12,9);cv.drawRect(neck,P(BG,1));cv.drawRect(neck,P(GREY,1,False,1.6))
    head=skia.Rect.MakeXYWH(-32,0,64,52)
    sh(lambda p:cv.drawRoundRect(head,14,14,p))
    ln=skia.Path();ln.moveTo(0,0);ln.lineTo(0,-13);cv.drawPath(ln,P(WHITE,1,False,2.2))
    cv.drawCircle(0,-16,5,P(MAG,1,glow=3));cv.drawCircle(0,-16,4,P(MAG,1))
    blink=1-0.92*max(0,1-abs((t%3.4)-1.7)*14) if abs((t%3.4)-1.7)<0.07 else 1
    es=pose.get('eye',1.0)
    for ex in (-15,5):
        h=15*es*blink;r=skia.Rect.MakeXYWH(ex,26-h/2,10,h)
        cv.drawRoundRect(r,4,4,P(CYAN,0.9,glow=3));cv.drawRoundRect(r,4,4,P(CYAN,1))
    cv.restore()
POSES={'hook':{'arm':(-1.0,-1.0),'eye':1.35},'sats':{'arm':(0.5,-1.3)},'clock':{'arm':(0.6,-0.6),'eye':1.0},
 'dist':{'arm':(-1.3,0.5)},'circles':{'arm':(0.5,-1.2)},'fourth':{'arm':(-1.1,-1.1),'eye':1.25},'outro':{'arm':(-1.2,-1.2),'eye':1.2}}

POSES_EXTRA={'_':{},'mics':{'arm':(0.5,-1.2)},'flip':{'arm':(-1.1,-1.1),'eye':1.2},'cancel':{'arm':(-1.2,0.5),'eye':1.3},'speed':{'arm':(0.5,-1.3),'eye':1.2},'limits':{'arm':(0.6,-0.6)}}
BLOCK_POSES=[{'arm':(-1.0,-1.0),'eye':1.3},{'arm':(0.5,-1.2)},{'arm':(0.6,-0.6)},{'arm':(-1.2,0.5),'eye':1.2}]
# ---------- helpers ----------
def label(cv,lines,t_l,y=290):
    for i,(s,c) in enumerate(lines):
        a=ss((t_l-i*0.12)/0.4)
        text(cv,s,540,y+i*86+(1-a)*24,'Black',76,c,a)
def stopwatch(cv,x,y,r,t,a=1):
    cv.drawCircle(x,y,r,P(BG,a));cv.drawCircle(x,y,r,P(CYAN,0.6*a,False,6,glow=4));cv.drawCircle(x,y,r,P(WHITE,a,False,3.5))
    k=skia.Rect.MakeXYWH(x-10,y-r-22,20,14);cv.drawRect(k,P(WHITE,a))
    ang=t*5-math.pi/2
    l=skia.Path();l.moveTo(x,y);l.lineTo(x+r*0.72*math.cos(ang),y+r*0.72*math.sin(ang));cv.drawPath(l,P(MAG,a,False,5))
    cv.drawCircle(x,y,6,P(WHITE,a))
def phone_marker(cv,t,x,y,a=1):
    k=(t*0.9)%1
    cv.drawCircle(x,y,10+50*k,P(MAG,a*(1-k)*0.9,False,3))
    k2=(t*0.9+0.5)%1;cv.drawCircle(x,y,10+50*k2,P(MAG,a*(1-k2)*0.9,False,3))
    cv.drawCircle(x,y,9,P(MAG,a,glow=6));cv.drawCircle(x,y,9,P(MAG,a));cv.drawCircle(x,y,3.5,P(WHITE,a))

def stage(cv,t):
    k,tl,pr=scene_at(t)
    if TOPIC=='anc': return stage_anc(cv,t,k,tl,pr)
    if TOPIC=='blocks': return stage_blocks(cv,t,k,tl,pr)
    cx,cy,R,ga=cam(t)
    # scene fade in/out
    sa=ss(tl/0.35)
    sats=[]
    show_sats=k in('hook','sats','clock','dist')
    satA=ss((t-3.0)/0.8) if k=='hook' else (1.0 if show_sats else 0)
    if k=='circles': satA=1-ss(tl/0.5)
    # back sats & rings
    if satA>0.01:
        for i in range(3):
            pts=ring_pts(i,cx,cy,R)
            for j in range(len(pts)-1):
                a,b=pts[j],pts[j+1]
                front=(a[2]+b[2])/2>0
                cv.drawLine(a[0],a[1],b[0],b[1],P(CYAN,satA*(0.35 if front else 0.12),False,1.8))
    # back sats
    sp=[sat_pos(t,i,cx,cy,R) for i in range(3)]
    for i,(x,y,z) in enumerate(sp):
        if z<0 and satA>0.01 and math.hypot(x-cx,y-cy)>R*0.98: draw_sat(cv,x,y,R/300*1.9,satA*0.6)
    draw_globe(cv,t,cx,cy,R,ga)
    mx,my,mz=marker_xy(t,cx,cy,R)
    if k in('hook','sats','clock','dist') and mz>0:
        phone_marker(cv,t,mx,my,sa if k!='hook' else ss((t-0.2)/0.6))
    for i,(x,y,z) in enumerate(sp):
        if satA>0.01 and (z>=0 or math.hypot(x-cx,y-cy)<=R*0.98): draw_sat(cv,x,y,R/300*1.9,satA)
    # scene specifics
    if k=='hook':
        label(cv,[("WHERE AM I?",WHITE)],tl)
        if t>2.4:
            a=ss((t-2.4)/0.5);stopwatch(cv,880,420,58*(0.6+0.4*a),t,a)
    elif k=='sats':
        label(cv,[("20,000 KM UP",CYAN)],tl)
        for i,(x,y,z) in enumerate(sp):
            for w in range(2):
                q=((t*0.8)+i*0.33+w*0.5)%1
                if satA>0: cv.drawCircle(x,y,14+70*q,P(MAG,(1-q)*0.7*satA*(1 if t>8 else 0.6),False,2.6))
    elif k=='clock':
        label(cv,[("ATOMIC CLOCKS",CYAN)],tl)
        x,y,z=sp[0]
        ax,ay=(170,640)
        rr=76;ca=ss(tl/0.6)
        cv.drawCircle(ax,ay,rr,P(BG,ca));cv.drawCircle(ax,ay,rr,P(CYAN,0.5*ca,False,7,glow=5));cv.drawCircle(ax,ay,rr,P(WHITE,ca,False,3.5))
        for h in range(12):
            a=h*math.pi/6;cv.drawLine(ax+rr*0.82*math.sin(a),ay-rr*0.82*math.cos(a),ax+rr*0.95*math.sin(a),ay-rr*0.95*math.cos(a),P(GREY,ca,False,3))
        a=t*1.6;cv.drawLine(ax,ay,ax+rr*0.7*math.sin(a),ay-rr*0.7*math.cos(a),P(MAG,ca,False,5))
        a=t*0.13;cv.drawLine(ax,ay,ax+rr*0.5*math.sin(a),ay-rr*0.5*math.cos(a),P(WHITE,ca,False,6))
        text(cv,'12:00:00.000000001',ax,ay+rr+46,'Bold',30,CYAN,ca)
        # message packet travels sat -> phone
        if tl>2.2:
            q=((tl-2.2)*0.55)%1;px=x+(mx-x)*q;py=y+(my-y)*q
            cv.drawLine(x,y,mx,my,P(CYAN,0.25,False,2))
            cv.drawCircle(px,py,13,P(CYAN,0.9,glow=6));cv.drawCircle(px,py,7,P(WHITE,1))
    elif k=='dist':
        label(cv,[("SPEED OF LIGHT",WHITE),("= DISTANCE",CYAN)],tl)
        x,y,z=sp[1]
        q=(tl*0.5)%1;cv.drawLine(x,y,mx,my,P(CYAN,0.3,False,2))
        px=x+(mx-x)*q;py=y+(my-y)*q
        cv.drawCircle(px,py,13,P(CYAN,0.9,glow=6));cv.drawCircle(px,py,7,P(WHITE,1))
        if tl>1.5: text(cv,'0.1 s  =  30,000 km',540,520,'Bold',44,MAG,ss((tl-1.5)/0.5),glow=6)
    elif k=='circles':
        label(cv,[("1 SATELLITE = A BALL",WHITE)] if t<33.5 else [("3 SATELLITES = A POINT",CYAN)],tl if t<33.5 else t-33.5,y=290)
        circles_scene(cv,t,tl,0)
    elif k=='fourth':
        label(cv,[("YOUR CLOCK IS OFF",MAG)] if t<40.2 else [("4TH SATELLITE FIXES IT",CYAN)],tl if t<40.2 else t-40.2)
        circles_scene(cv,t,tl,1)
    else:
        label(cv,[("GPS =",WHITE)],tl)
        items=[("a stopwatch",CYAN),("the speed of light",WHITE),("4 voices from the sky",MAG)]
        for i,(s,c) in enumerate(items):
            a=ss((tl-1.2-i*1.0)/0.5);text(cv,s,540,700+i*74+(1-a)*20,'Bold',52,c,a)
        a=ss((tl-5.2)/0.6)
        text(cv,BRAND,540,945,'Black',54,WHITE,a,glow=5)

SATC=[(330,560),(760,580),(520,880)]
PT=(560,700)
def circles_scene(cv,t,tl,mode):
    fo=1.0
    sats=SATC
    err=0
    if mode==0:
        n=1 if t<33.5 else 3
        ap=[ss(tl/0.7), ss((t-33.6)/0.7), ss((t-34.4)/0.7)]
        ap[0]=ss(tl/0.7)
        if t<33.5: ap[1]=ap[2]=0
        erroffs=[0,0,0]
    else:
        ap=[1,1,1]
        e=(1-ss((t-41.0)/2.2))
        erroffs=[60*e,-46*e,38*e]
    cols=[CYAN,MAG,WHITE]
    for i in range(3):
        x,y=sats[i];r0=math.hypot(PT[0]-x,PT[1]-y)+erroffs[i]
        r=r0*ap[i]
        if ap[i]>0.01:
            cv.drawCircle(x,y,r,P(cols[i],0.05*ap[i],glow=0))
            cv.drawCircle(x,y,r,P(cols[i],0.9*ap[i],False,4,glow=4))
            cv.drawCircle(x,y,r,P(cols[i],ap[i],False,2.4))
            draw_sat(cv,x,y,1.5,1)
    if mode==1:
        if t>41.0:
            x,y=860,480
            draw_sat(cv,x,y,1.7,ss((t-41)/0.5))
            cv.drawCircle(x,y,44,P(CYAN,0.6*ss((t-41)/0.5),False,3))
            text(cv,'+1',x,y-62,'Black',44,CYAN,ss((t-41)/0.5))
    # intersection point
    visible=(mode==1) or t>35.5
    if visible:
        a=ss((t-35.8)/0.5) if mode==0 else 1
        cv.drawCircle(PT[0],PT[1],9,P(MAG,a,glow=6));cv.drawCircle(PT[0],PT[1],9,P(MAG,a));cv.drawCircle(PT[0],PT[1],3.5,P(WHITE,a))
        if mode==0 and t>36: text(cv,'YOU',PT[0]+70,PT[1]-20,'Black',34,MAG,ss((t-36)/0.4))
        if mode==1:
            if t<41: text(cv,'clock error?',PT[0]+90,PT[1]-20,'Black',34,MAG,1)
            else:
                if t>43.2: text(cv,'FIXED',PT[0]+100,PT[1]-20,'Black',34,CYAN,ss((t-43.2)/0.4))


# ---------- topic: noise cancelling ----------
KA=[0.020,0.047,0.090,0.170,0.310];AA=[1,.7,.5,.4,.3];WA=[3,4.7,7,9,13]
def sig(x,t,jag=1.0):
    return sum(a*math.sin(k*jag*x-w*t) for a,k,w in zip(AA,KA,WA))/2.4
def wave(cv,y0,amp,fn,c,a=1,x0=60,x1=1020,sw=5,glow=6):
    pth=skia.Path();n=160
    for i in range(n+1):
        x=x0+(x1-x0)*i/n;y=y0-amp*fn(x)
        (pth.moveTo if i==0 else pth.lineTo)(x,y)
    if glow: cv.drawPath(pth,P(c,0.55*a,False,sw+4,glow=glow))
    cv.drawPath(pth,P(c,a,False,sw))
def slam(cv,s_,x,y,c,tl,size=96,glow=8):
    k=1+0.55*math.exp(-tl*9);cv.save();cv.translate(x,y);cv.scale(k,k)
    text(cv,s_,0,0,'Black',size,c,1,glow=glow);cv.restore()
def earcup(cv,x,y,a=1,pulse=0):
    r=skia.Rect.MakeXYWH(x-75,y-125,150,250)
    cv.drawRoundRect(r,60,60,P(BG,a));cv.drawRoundRect(r,60,60,P(CYAN,0.5*a,False,9,glow=6));cv.drawRoundRect(r,60,60,P(WHITE,a,False,4))
    cv.drawCircle(x+10,y,46,P(CYAN,0.14*a));cv.drawCircle(x+10,y,46,P(CYAN,0.8*a,False,3))
    cv.drawCircle(x+10,y,14,P(CYAN,a))
def stage_anc(cv,t,k,tl,pr):
    dur=SCENE_T[k][1]-SCENE_T[k][0];Y=660
    if k=='hook':
        F=ENDS[0]-1.05
        if t<0.35:
            cv.translate((np.random.rand()-.5)*26*(1-t/0.35),(np.random.rand()-.5)*26*(1-t/0.35))
        if t<F-0.6:
            amp=170*(1+0.12*math.sin(t*40))
            wave(cv,Y,amp,lambda x:sig(x,t*2.2,1.6),CYAN,1,sw=5)
            slam(cv,"JET ENGINE",540,330,WHITE,t)
        elif t<F:
            u=ss((t-(F-0.6))/0.6)
            wave(cv,Y,170,lambda x:sig(x,t*2.2,1.6),CYAN,1)
            wave(cv,Y,170,lambda x:-sig(x,t*2.2,1.6),MAG,u)
            text(cv,"+ MORE SOUND",540,330,'Black',76,MAG,1,glow=8)
        else:
            d=t-F;u=ss(d/0.25)
            wave(cv,Y,170*(1-u),lambda x:sig(x,t*2.2,1.6),CYAN,1-u*0.8,glow=0)
            wave(cv,Y,170*(1-u),lambda x:-sig(x,t*2.2,1.6),MAG,1-u*0.8,glow=0)
            cv.drawLine(60,Y,1020,Y,P(WHITE,0.5*u,False,14,glow=10));cv.drawLine(60,Y,1020,Y,P(WHITE,u,False,5))
            slam(cv,"SILENCE",540,330,WHITE,d,110,12)
    elif k=='mics':
        text(cv,"MICS LISTEN",540,330,'Black',76,WHITE,ss(tl/0.3))
        earcup(cv,760,Y)
        for i in range(6):
            r=(tl*170+i*95)%570
            cv.drawCircle(150,Y,24+r,P(CYAN,0.85*(1-r/570),False,4))
        cv.drawCircle(150,Y,16,P(WHITE,1));text(cv,"NOISE",150,Y+62,'Bold',30,GREY)
        q=0.5+0.5*math.sin(tl*7);cv.drawCircle(685,Y-95,9+4*q,P(MAG,1,glow=7));cv.drawCircle(685,Y-95,9,P(MAG,1))
        text(cv,"MIC",685,Y-130,'Bold',30,MAG)
    elif k=='flip':
        text(cv,"FLIP IT",540,330,'Black',76,CYAN,ss(tl/0.3))
        m=ss((tl-0.9)/1.5);sign=math.cos(math.pi*m)
        wave(cv,540,110,lambda x:sig(x,t*2,0.7),CYAN,1)
        wave(cv,800,110,lambda x:sign*sig(x,t*2,0.7),MAG,1)
        text(cv,"upside down" if m>0.5 else "copy",540,930,'SemiBold',34,GREY)
    elif k=='cancel':
        text(cv,"PEAK + VALLEY = 0",540,330,'Black',70,WHITE,ss(tl/0.3))
        wave(cv,Y,130,lambda x:sig(x,t*2,0.7),CYAN,0.85,glow=0)
        wave(cv,Y,130,lambda x:-sig(x,t*2,0.7),MAG,0.85,glow=0)
        u=ss((tl-0.8)/0.7);cv.drawLine(60,Y,1020,Y,P(WHITE,0.5*u,False,14,glow=10));cv.drawLine(60,Y,1020,Y,P(WHITE,u,False,5))
        if tl>1.5: text(cv,"SOUND + ANTI-SOUND = SILENCE",540,880,'SemiBold',32,GREY,ss((tl-1.5)/0.5))
    elif k=='speed':
        text(cv,"UNDER 1 MS",540,330,'Black',76,MAG,ss(tl/0.3),glow=6)
        d=150*(1-ss(tl/(dur*0.6)))
        wave(cv,Y,110,lambda x:sig(x,t*2,0.7),CYAN,0.6,glow=0,sw=3)
        wave(cv,Y,110,lambda x:-sig(x-d,t*2,0.7),MAG,0.6,glow=0,sw=3)
        wave(cv,Y,110,lambda x:sig(x,t*2,0.7)-sig(x-d,t*2,0.7),WHITE,1,sw=5)
        text(cv,"late = echo" if d>12 else "on time = silence",540,900,'SemiBold',34,GREY)
    elif k=='limits':
        text(cv,"BEST ON HUMS",540,330,'Black',76,CYAN,ss(tl/0.3))
        text(cv,"STEADY HUM",310,470,'Bold',40,WHITE);text(cv,"SUDDEN SOUND",770,470,'Bold',40,WHITE)
        wave(cv,Y,90,lambda x:math.sin(0.03*x-t*6),CYAN,0.9,60,520,glow=0,sw=4)
        wave(cv,Y,90,lambda x:-math.sin(0.03*x-t*6),MAG,0.9,60,520,glow=0,sw=4)
        cv.drawLine(60,Y,520,Y,P(WHITE,1,False,5))
        def spike(x):
            ph=(x-560)/460*3-t*0.8;q=ph%1;return 1.4*math.exp(-((q-0.5)*14)**2)*(1 if int(ph)%2==0 else -1)
        wave(cv,Y,90,spike,CYAN,0.9,560,1020,glow=0,sw=4)
        wave(cv,Y,90,lambda x:-0.35*spike(x+40),MAG,0.7,560,1020,glow=0,sw=3)
        wave(cv,Y,90,lambda x:spike(x)-0.35*spike(x+40),WHITE,1,560,1020,sw=4)
        text(cv,"EASY",310,880,'Black',50,CYAN,ss((tl-1)/0.4));text(cv,"HARD",770,880,'Black',50,MAG,ss((tl-2.2)/0.4))
    else:
        text(cv,"NOISE CANCELLING =",540,330,'Black',64,WHITE,ss(tl/0.4))
        for i,(s_,c) in enumerate([("a microphone",CYAN),("a mirror image",WHITE),("perfect timing",MAG)]):
            a=ss((tl-1.0-i*1.0)/0.5);text(cv,s_,540,620+i*84+(1-a)*20,'Bold',56,c,a)
        text(cv,BRAND,540,945,'Black',54,WHITE,ss((tl-4.6)/0.6),glow=5)


# ---------- scene building blocks (topic: blocks) ----------
import re
def wrap(s_,w,size,maxw):
    f=font(w,size);lines=[];cur=''
    for wd in s_.split():
        tr=(cur+' '+wd).strip()
        if cur and f.measureText(tr)>maxw: lines.append(cur);cur=wd
        else: cur=tr
    if cur: lines.append(cur)
    return lines
def arrow(cv,x0,y0,x1,y1,c,a=1):
    cv.drawLine(x0,y0,x1,y1,P(c,a,False,5));ang=math.atan2(y1-y0,x1-x0)
    for d in (2.6,-2.6): cv.drawLine(x1,y1,x1-26*math.cos(ang+d*0.16+0),y1-26*math.sin(ang+d*0.16),P(c,a,False,5))
def v_stat(cv,d,tl,dur):
    val=str(d.get('value',''));m=re.match(r'^([^\d]*)([\d][\d,\.]*)(.*)$',val)
    u=ss(tl/0.25)
    if m:
        pre,num,suf=m.groups();dec=len(num.split('.')[1]) if '.' in num else 0
        tgt=float(num.replace(',',''));cur=tgt*ss(tl/1.3)
        txt=pre+(format(cur,',.%df'%dec))+suf
    else: txt=val
    k=1+0.5*math.exp(-tl*8)
    size=190 if len(txt)<9 else (140 if len(txt)<13 else 100)
    cv.save();cv.translate(540,700);cv.scale(k,k);text(cv,txt,0,0,'Black',size,CYAN,u,glow=10);cv.restore()
    for i,l in enumerate(wrap(str(d.get('caption','')),'SemiBold',44,880)): text(cv,l,540,790+i*54,'SemiBold',44,GREY,ss((tl-0.6)/0.4))
def v_flow(cv,d,tl,dur):
    items=d.get('items',[])[:4];n=len(items);gap=70;bw=(920-gap*(n-1))/max(n,1);bw=min(bw,230);tot=bw*n+gap*(n-1);x0=540-tot/2;y=650;bh=170
    for i,it in enumerate(items):
        a=ss((tl-0.3-i*0.7)/0.4);x=x0+i*(bw+gap)
        r=skia.Rect.MakeXYWH(x,y-bh/2+(1-a)*20,bw,bh)
        cv.drawRoundRect(r,22,22,P(BG,a));cv.drawRoundRect(r,22,22,P(CYAN,0.45*a,False,9,glow=6));cv.drawRoundRect(r,22,22,P(WHITE,a,False,3.5))
        ls=wrap(str(it),'Bold',34,bw-28)
        for j,l in enumerate(ls): text(cv,l,x+bw/2,y-(len(ls)-1)*22+j*44+12+(1-a)*20,'Bold',34,WHITE,a)
        if i<n-1:
            aa=ss((tl-0.6-i*0.7)/0.4);arrow(cv,x+bw+10,y,x+bw+gap-10,y,MAG,aa)
    t0=0.3+n*0.7
    if tl>t0 and n>1:
        q=((tl-t0)*0.45)%1;px=x0+bw/2+(tot-bw)*q;cv.drawCircle(px,y+bh/2+36,11,P(CYAN,1,glow=6));cv.drawCircle(px,y+bh/2+36,6,P(WHITE,1))
def v_compare(cv,d,tl,dur):
    for si,(side,cx_) in enumerate((('left',300),('right',780))):
        sd=d.get(side,{});c=CYAN if si==0 else MAG;a0=ss((tl-0.3-si*0.5)/0.4)
        r=skia.Rect.MakeXYWH(cx_-225,450,450,420)
        cv.drawRoundRect(r,26,26,P(BG,a0));cv.drawRoundRect(r,26,26,P(c,0.4*a0,False,9,glow=6));cv.drawRoundRect(r,26,26,P(c,a0,False,3.5))
        text(cv,str(sd.get('title','')),cx_,520,'Black',42,c,a0)
        for i,pt in enumerate(sd.get('points',[])[:3]):
            a=ss((tl-0.9-si*0.5-i*0.5)/0.4)
            for j,l in enumerate(wrap(str(pt),'SemiBold',32,400)[:2]): text(cv,l,cx_,600+i*96+j*38+(1-a)*14,'SemiBold',32,WHITE,a)
def v_bars(cv,d,tl,dur):
    items=d.get('items',[])[:5];y0=500;rowh=min(120,420/max(len(items),1))
    for i,it in enumerate(items):
        lab,val=str(it[0]),float(it[1]);txt=str(it[2]) if len(it)>2 else ''
        a=ss((tl-0.3-i*0.4)/0.4);g=ss((tl-0.4-i*0.4)/1.0);y=y0+i*rowh
        text(cv,lab,60,y+36,'Bold',38,WHITE,a,align='l')
        r=skia.Rect.MakeXYWH(60,y+52,900*val*g,30);cv.drawRoundRect(r,10,10,P(CYAN if i%2==0 else MAG,0.35*a,glow=8));cv.drawRoundRect(r,10,10,P(CYAN if i%2==0 else MAG,a))
        if txt: text(cv,txt,60+900*val*g+14,y+80,'Bold',34,WHITE,a*g,align='l')
def v_list(cv,d,tl,dur):
    for i,it in enumerate(d.get('items',[])[:4]):
        a=ss((tl-0.3-i*0.8)/0.4);y=560+i*110+(1-a)*18
        cv.drawCircle(120,y-14,13,P(MAG,a,glow=5));cv.drawCircle(120,y-14,9,P(MAG,a))
        for j,l in enumerate(wrap(str(it),'Bold',46,780)[:2]): text(cv,l,160,y+j*50,'Bold',46,WHITE,a,align='l')
def v_wave(cv,d,tl,dur,t):
    mode=d.get('mode','chaos');Y=680
    if mode=='chaos': wave(cv,Y,170,lambda x:sig(x,t*2.2,1.6),CYAN)
    elif mode=='hum': wave(cv,Y,130,lambda x:math.sin(0.03*x-t*5),CYAN)
    elif mode=='cancel':
        wave(cv,Y,130,lambda x:sig(x,t*2,0.7),CYAN,0.85,glow=0);wave(cv,Y,130,lambda x:-sig(x,t*2,0.7),MAG,0.85,glow=0)
        u=ss((tl-0.8)/0.7);cv.drawLine(60,Y,1020,Y,P(WHITE,u,False,5))
    elif mode=='pulse':
        def f(x):
            ph=(x-60)/960*4-t*0.9;q=ph%1;return 1.3*math.exp(-((q-0.5)*12)**2)
        wave(cv,Y,130,f,CYAN)
    else: wave(cv,Y,110,lambda x:sig(x,t*2,0.7),CYAN)
def v_globe(cv,d,tl,dur,t):
    R=290;cx,cy=540,690;draw_globe(cv,t,cx,cy,R,1.0);mx,my,mz=marker_xy(t,cx,cy,R)
    if mz>0: phone_marker(cv,t,mx,my,1)
    for i in range(3):
        x,y,z=sat_pos(t,i,cx,cy,R);draw_sat(cv,x,y,R/300*1.9,1)
VIS={'stat':v_stat,'flow':v_flow,'compare':v_compare,'bars':v_bars,'list':v_list}
def stage_blocks(cv,t,k,tl,pr):
    dd=SCENE_DEF.get(k,{});dur=SCENE_T[k][1]-SCENE_T[k][0];first=(k==list(SCENE_T)[0])
    if first and t<0.35:
        cv.translate((np.random.rand()-.5)*24*(1-t/0.35),(np.random.rand()-.5)*24*(1-t/0.35))
    lab=dd.get('label','');c=MAG if dd.get('accent')=='magenta' else (WHITE if dd.get('accent')=='white' else CYAN)
    if lab:
        ls=wrap(lab.upper(),'Black',76,940)[:2]
        for i,l in enumerate(ls):
            if first: slam(cv,l,540,330+i*86,c if i else WHITE,tl)
            else: text(cv,l,540,330+i*86+(1-ss(tl/0.3))*16,'Black',76,c if i else WHITE,ss(tl/0.3))
    v=dd.get('visual',{});ty=v.get('type')
    if ty=='wave': v_wave(cv,v,tl,dur,t)
    elif ty=='globe': v_globe(cv,v,tl,dur,t)
    elif ty in VIS: VIS[ty](cv,v,tl,dur)

# ---------- frame ----------
def frame(cv,t):
    cv.clear(skia.Color(*BG))
    # dot grid
    dp=P(DIM,0.5,False,3)
    pts=[skia.Point(x,y) for y in range(40,H,60) for x in range(30,W,60)]
    cv.drawPoints(skia.Canvas.kPoints_PointMode,pts,dp)
    # stars
    rng=np.random.RandomState(4)
    for i in range(45):
        sx=rng.rand()*W;sy=230+rng.rand()*760;tw=0.4+0.6*abs(math.sin(t*0.8+i))
        cv.drawCircle(sx,sy,1.4+rng.rand(),P(WHITE,0.35*tw))
    stage(cv,t)
    # header
    dx=560-font('Black',46).measureText(BRAND)/2-30
    cv.drawCircle(dx,153,9,P(CYAN,1,glow=4));cv.drawCircle(dx,153,9,P(CYAN,1))
    text(cv,BRAND,560,168,'Black',46,WHITE)
    text(cv,'TECH IN 60 SECONDS',540,208,'SemiBold',22,GREY)
    k,tl,pr=scene_at(t)
    draw_pip(cv,t,BLOCK_POSES[list(SCENE_T).index(k)%4] if TOPIC=='blocks' else POSES.get(k,POSES_EXTRA.get(k,{'arm':(0.6,-0.6)})))
    # caption band
    shader=skia.GradientShader.MakeLinear([skia.Point(0,1380),skia.Point(0,1470)],[skia.Color(11,13,16,0),skia.Color(11,13,16,255)])
    p=skia.Paint(Shader=shader);cv.drawRect(skia.Rect.MakeXYWH(0,1380,W,H-1380),p)
    cur=None
    for c in CH:
        if c[0][1]-0.05<=t<c[-1][2]+0.35: cur=c;break
    if cur:
        f=font('Bold',68);wd=f.measureText(" ".join(w[0] for w in cur));x=540-wd/2;y=1560
        sp=f.measureText(" ")
        for w in cur:
            wt=f.measureText(w[0]);on=w[1]-0.03<=t<w[2]
            cc=CYAN if on else WHITE
            if on: cv.drawString(w[0],x,y,f,P(CYAN,0.7,glow=8))
            cv.drawString(w[0],x,y,f,P(cc,1 if (on or t>=w[1]) else 0.55))
            x+=wt+sp
    # fade in/out
    fa=1
    fo=ss((DUR-t)/0.5)
    a=min(fa,fo)
    if a<1: cv.drawRect(skia.Rect.MakeWH(W,H),P(BG,1-a))

def render_range(a,b,out):
    surf=skia.Surface(W,H);cv=surf.getCanvas()
    ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgba','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',out],stdin=subprocess.PIPE)
    for n in range(a,b):
        frame(cv,n/FPS)
        arr=surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
        ff.stdin.write(arr.tobytes())
    ff.stdin.close();ff.wait()

def make_sfx(path):
    import wave
    SR=44100;n=int(SR*DUR);t=np.arange(n)/SR;rng=np.random.RandomState(1)
    pad=sum(np.sin(2*np.pi*f*t+p)*a for f,p,a in((55,0,.5),(82.4,1,.3),(110,2,.25),(164.8,3,.12)))
    pad*=0.6+0.4*np.sin(2*np.pi*0.08*t);out=pad*0.035
    for k,(a0,b0) in list(SCENE_T.items())[1:]:
        i=int((a0-0.15)*SR);m=min(int(0.7*SR),n-i);tt=np.linspace(0,1,m)
        lp=np.convolve(rng.randn(m),np.ones(40)/40,'same');out[i:i+m]+=lp*np.sin(np.pi*tt)**2*0.175
    m=int(0.6*SR);tt=np.arange(m)/SR;out[:m]+=np.sin(2*np.pi*58*tt)*np.exp(-tt*7)*0.55+rng.randn(m)*np.exp(-tt*40)*0.35
    if TOPIC=='anc':
        i=int((ENDS[0]-1.05)*SR);m=int(0.35*SR);tt=np.arange(m)/SR
        out[i:i+m]+=np.sin(2*np.pi*(1200*tt-2200*tt*tt))*np.exp(-tt*9)*0.25
        k2=int(0.18*SR);out[i-k2:i]*=0.5
    out=np.clip(out,-1,1);s=(np.stack([out,out],1)*32767).astype('<i2')
    w=wave.open(path,'wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes(s.tobytes());w.close()

def prep_job(job):
    """If script.json has no timings: build audio.mp3 from s00.mp3.. and fill ends/scenes/duration."""
    global SCENE_T,DUR,TOPIC,ENDS
    p=os.path.join(job,'script.json');j=json.load(open(p))
    if 'duration' not in j or not os.path.exists(os.path.join(job,'audio.mp3')):
        ss_=j['sentences'];t=0.05;starts=[];durs=[]
        TRIM='silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,areverse'
        for i,x in enumerate(ss_):
            f=os.path.join(job,'t%02d.wav'%i)
            subprocess.check_call(['ffmpeg','-y','-loglevel','error','-i',os.path.join(job,'s%02d.mp3'%i),'-af',TRIM,f])
            d=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]).decode().strip())
            starts.append(t);durs.append(d);nxt=ss_[i+1]['scene'] if i+1<len(ss_) else None
            t+=d+(0.22 if nxt==x['scene'] else 0.42)
        cmd=['ffmpeg','-y','-loglevel','error'];flt=[]
        for i,x in enumerate(ss_):
            cmd+=['-i',os.path.join(job,'t%02d.wav'%i)];ms=int(starts[i]*1000)
            flt.append('[%d:a]aresample=44100,aformat=channel_layouts=mono,adelay=%d:all=1[a%d]'%(i,ms,i))
        flt.append(''.join('[a%d]'%i for i in range(len(ss_)))+'amix=inputs=%d:normalize=0[m]'%len(ss_))
        cmd+=['-filter_complex',';'.join(flt),'-map','[m]','-b:a','192k',os.path.join(job,'audio.mp3')]
        subprocess.check_call(cmd)
        scenes={};
        for i,x in enumerate(ss_):
            x['end']=round(starts[i]+durs[i]+0.18,3)
            if x['scene'] not in scenes: scenes[x['scene']]=[0.0 if not scenes else round(starts[i]-0.3,3),0]
        names=list(scenes)
        for a,b in zip(names,names[1:]): scenes[a][1]=scenes[b][0]
        total=starts[-1]+durs[-1]+1.8;scenes[names[-1]][1]=round(total,3)
        j['scenes']=scenes;j['duration']=round(total,3);json.dump(j,open(p,'w'),indent=1)
    SCENE_T={k:tuple(v) for k,v in j['scenes'].items()};DUR=j['duration'];TOPIC=j.get('topic','gps');ENDS=[x['end'] for x in j['sentences']]
    for _x in j['sentences']: SCENE_DEF.setdefault(_x['scene'],_x)

def build(job,outfile):
    os.environ['PC_JOB']=job;prep_job(job)
    tmp=os.path.join(job,'tmp');os.makedirs(tmp,exist_ok=True)
    total=int(DUR*FPS);half=total//2
    ps=[subprocess.Popen([sys.executable,os.path.abspath(__file__),'part',str(a),str(b),os.path.join(tmp,f'p{i}.mp4')],env=dict(os.environ)) for i,(a,b) in enumerate(((0,half),(half,total)))]
    for p in ps:
        if p.wait()!=0: sys.exit('render part failed')
    make_sfx(os.path.join(tmp,'sfx.wav'))
    open(os.path.join(tmp,'list.txt'),'w').write("file p0.mp4\nfile p1.mp4\n")
    subprocess.check_call(['ffmpeg','-y','-loglevel','error','-f','concat','-i',os.path.join(tmp,'list.txt'),'-i',os.path.join(job,'audio.mp3'),'-i',os.path.join(tmp,'sfx.wav'),
     '-filter_complex','[1:a]apad[v];[v][2:a]amix=inputs=2:normalize=0,loudnorm=I=-15:TP=-1.5[a]','-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-t',str(DUR),outfile])

if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='stills':
        surf=skia.Surface(W,H);cv=surf.getCanvas()
        for t in [float(x) for x in sys.argv[2:]]:
            frame(cv,t);surf.makeImageSnapshot().save(f'still_{t:05.1f}.png',skia.kPNG)
    elif cmd=='build':
        build(sys.argv[2],sys.argv[3])
    elif cmd=='part':
        a,b,out=int(sys.argv[2]),int(sys.argv[3]),sys.argv[4];render_range(a,b,out)
