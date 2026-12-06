from __future__ import annotations
import math
import time
from PySide6.QtCore import Qt, QRectF, QPointF, QSize, Signal, QVariantAnimation
from PySide6.QtGui import (QColor, QPainter, QPen, QBrush, QFont, QIcon, QPixmap,
                           QPainterPath, QLinearGradient, QRadialGradient, QPolygonF)
from PySide6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QAbstractButton, QSizePolicy)

PALETTES={
    "Aurora":("#0b1017","#121b26","#1b2936","#354458","#69edc5","#83acff","#eff6fb","#99abbd"),
    "Ultravioletto":("#110e19","#1a1526","#292038","#493858","#c7a2ff","#ff8cbe","#f7f1fc","#b1a3c3"),
    "Ambra":("#14110e","#211b17","#322920","#59483a","#ffbd76","#a6d9bb","#fff4e8","#c2ae9b")}
LAMPS=("#bc8df9","#fb6277","#75df99","#bc8df9","#fb6277","#699dff")
MOBILE=("#fb6277","#699dff","#699dff","#bc8df9")
ICONS={
    "Dashboard":[[(2,3),(10,3),(10,10),(2,10),(2,3)],[(14,3),(22,3),(22,13),(14,13),(14,3)],[(2,14),(10,14),(10,21),(2,21),(2,14)],[(14,17),(22,17),(22,21),(14,21),(14,17)]],
    "Luci":[[(6,4),(18,4),(16,11),(8,11),(6,4)],[(8,15),(5,20)],[(12,15),(12,22)],[(16,15),(19,20)]],
    "Audio / Musica":[[(2,11),(2,14)],[(6,7),(6,17)],[(10,3),(10,21)],[(14,8),(14,16)],[(18,5),(18,19)],[(22,10),(22,14)]],
    "Effetti":[[(14,2),(4,14),(11,14),(10,22),(21,9),(14,9),(14,2)]],
    "Scene":[[(3,6),(12,2),(21,6),(12,10),(3,6)],[(3,12),(12,16),(21,12)],[(3,18),(12,22),(21,18)]],
    "Macchina del fumo":[[(2,19),(21,19)],[(5,15),(8,12),(6,8),(8,4)],[(11,15),(14,12),(12,8),(14,4)],[(17,15),(20,12),(18,8),(20,4)]],
    "Dispositivi e rete":[[(6,3),(18,3),(18,11),(6,11),(6,3)],[(12,11),(12,15)],[(4,19),(4,15),(20,15),(20,19)],[(10,20),(14,20)]],
    "Impostazioni":[[(2,6),(8,6)],[(12,6),(22,6)],[(9,3),(9,9)],[(2,13),(15,13)],[(18,10),(18,16)],[(20,13),(22,13)],[(2,20),(5,20)],[(8,17),(8,23)],[(11,20),(22,20)]]}


def tint(color,a):
    c=QColor(color);c.setAlpha(a);return c


def vector_icon(name,color,size=24):
    pm=QPixmap(size*2,size*2);pm.fill(Qt.transparent); p=QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing);p.scale(size*2/24,size*2/24)
    p.setPen(QPen(QColor(color),1.6,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    for line in ICONS.get(name,[]):
        p.drawPolyline(QPolygonF([QPointF(x,y) for x,y in line]))
    p.end();pm.setDevicePixelRatio(2);return QIcon(pm)


class Mark(QWidget):
    def __init__(self,color,size=36):
        super().__init__();self.color=color;self.setFixedSize(size,size)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.scale(self.width()/40,self.height()/40)
        path=QPainterPath();path.moveTo(5,31);path.lineTo(12,9);path.lineTo(25,31);path.lineTo(33,8)
        p.setPen(QPen(QColor(self.color),5,Qt.SolidLine,Qt.SquareCap,Qt.MiterJoin));p.drawPath(path)


def label(text,kind=""):
    w=QLabel(text);w.setProperty("kind",kind);return w


def panel():
    box=QFrame();box.setObjectName("panel");v=QVBoxLayout(box)
    v.setContentsMargins(18,16,18,16);v.setSpacing(10);return box,v


def row(*widgets):
    h=QHBoxLayout();h.setSpacing(9)
    for w in widgets:
        if w is None:h.addStretch()
        else:h.addWidget(w)
    return h


class HoverButton(QPushButton):
    def __init__(self,text):
        super().__init__(text);self.glow=0.
        self.hover=QVariantAnimation(self);self.hover.setDuration(125)
        self.hover.valueChanged.connect(self._step)
    def _step(self,value):self.glow=value;self.update()
    def _to(self,value):
        self.hover.stop();self.hover.setStartValue(self.glow);self.hover.setEndValue(value);self.hover.start()
    def enterEvent(self,e):self._to(1.);super().enterEvent(e)
    def leaveEvent(self,e):self._to(0.);super().leaveEvent(e)
    def paintEvent(self,e):
        super().paintEvent(e)
        if self.glow>.005 and self.isEnabled():
            p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(230,246,255,int(72*self.glow)),1.5))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),7,7)


def btn(text,fn=None,kind=""):
    b=HoverButton(text);b.setProperty("kind",kind);b.setCursor(Qt.PointingHandCursor)
    if fn:b.clicked.connect(lambda checked=False:fn())
    return b


class StatusLight(QWidget):
    def __init__(self,color):
        super().__init__();self.color=color;self.online=False;self.setFixedSize(20,20)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
        v=(math.sin(time.monotonic()*3.5)+1)/2 if self.online else 0
        c=self.color if self.online else "#647182"
        p.setBrush(tint(c,int(18+32*v)));p.drawEllipse(QPointF(10,10),6+2*v,6+2*v)
        p.setBrush(QColor(c));p.drawEllipse(QPointF(10,10),3.7,3.7)


class Switch(QAbstractButton):
    def __init__(self,text,checked,color):
        super().__init__();self.setText(text);self.setCheckable(True);self.setChecked(checked)
        self.value=float(checked);self.color=color;self.setCursor(Qt.PointingHandCursor);self.setMinimumHeight(34)
        self.anim=QVariantAnimation(self);self.anim.setDuration(145)
        self.anim.valueChanged.connect(self._step);self.toggled.connect(self._move)
    def sizeHint(self):return QSize(57+self.fontMetrics().horizontalAdvance(self.text()),34)
    def _step(self,n):self.value=n;self.update()
    def _move(self,on):
        self.anim.stop();self.anim.setStartValue(self.value);self.anim.setEndValue(float(on));self.anim.start()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        y=self.height()/2;p.setPen(Qt.NoPen);p.setBrush(tint(self.color,int(55+150*self.value)))
        p.drawRoundedRect(QRectF(1,y-9,35,18),9,9)
        p.setBrush(QColor("#eef5fb"));p.drawEllipse(QPointF(10+17*self.value,y),6,6)
        p.setPen(self.palette().windowText().color());p.drawText(QRectF(47,0,self.width()-47,self.height()),Qt.AlignVCenter,self.text())


class Stage(QWidget):
    clicked=Signal(int)
    mobile_clicked=Signal()
    fog_clicked=Signal()
    def __init__(self,palette):
        super().__init__();self.colors=palette;self.setMinimumHeight(265)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.mask=0;self.online=True;self.order=list(range(6));self.names=[];self.groups=[];self.hits=[]
        self.mobile_on=False;self.mobile_online=False;self.mobile_extra_on=False
        self.fog_on=False;self.fog_online=False;self.fog_hit=None
        self.command_preview=False
        self.view="Palco";self.map_side="Destra"
    def mousePressEvent(self,e):
        if self.fog_hit and self.fog_hit.contains(e.position()):
            self.fog_clicked.emit();return
        for rect,i in self.hits:
            if rect.contains(e.position()):
                if i==-1:self.mobile_clicked.emit()
                else:self.clicked.emit(i)
                return
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height();bg,card,raised,border,acc,alt,fg,muted=self.colors
        p.setPen(Qt.NoPen);p.setBrush(QColor(bg));p.drawRoundedRect(QRectF(0,0,w,h),10,10);self.hits=[]
        self.fog_hit=None
        def fog_marker(rect):
            self.fog_hit=rect
            active=bool(self.fog_online and self.fog_on)
            # Compact fog machine: no repeated name inside the small dashboard.
            p.setPen(QPen(QColor(acc if active else border),1.2))
            p.setBrush(QColor(raised if active else card))
            p.drawRoundedRect(rect,8,8)
            h0=rect.height()
            body=QRectF(rect.left()+10,rect.top()+h0*.26,rect.width()*.48,h0*.46)
            p.setPen(QPen(QColor(border),1));p.setBrush(QColor(card))
            p.drawRoundedRect(body,4,4)
            nozzle=QRectF(body.right()-2,body.top()+body.height()*.22,10,body.height()*.52)
            p.drawRoundedRect(nozzle,3,3)
            p.setPen(Qt.NoPen);p.setBrush(QColor(acc if active else muted))
            p.drawEllipse(QPointF(body.left()+10,body.center().y()),3.5,3.5)
            for x in (body.left()+12,body.right()-10):
                p.setBrush(QColor('#0d141d'))
                p.drawEllipse(QPointF(x,body.bottom()+2),3.7,3.7)
            if self.fog_online:
                plume=QPainterPath();x=nozzle.right();y=nozzle.center().y()
                plume.moveTo(x,y)
                plume.cubicTo(x+10,y-9,x+18,y+4,x+29,y-7)
                plume.cubicTo(x+21,y+7,x+12,y+6,x,y+4)
                plume.closeSubpath()
                p.setBrush(tint(acc if active else '#cfe0ee',125 if active else 18))
                p.drawPath(plume)
            state='ON' if active else 'OFF'
            p.setPen(QColor(acc if active else muted))
            p.drawText(QRectF(rect.right()-38,rect.top()+4,30,rect.height()-8),Qt.AlignCenter,state)
        def fixture(rect,colors,indices,title,mobile=False):
            p.setPen(QPen(QColor(border),1));p.setBrush(QColor(card));p.drawRoundedRect(rect,8,8)
            p.setPen(QColor(fg));p.drawText(QRectF(rect.x(),rect.y()+4,rect.width(),19),Qt.AlignCenter,title)
            col=rect.width()/len(colors); top=rect.y()+32; floor=rect.bottom()-28
            for j,(c,i) in enumerate(zip(colors,indices)):
                x=rect.x()+(j+.5)*col;on=self.mobile_on and self.mobile_online if mobile else self.online and bool(self.mask&(1<<i))
                path=QPainterPath();path.moveTo(x-7,top+6);path.lineTo(x-col*.43,floor);path.lineTo(x+col*.43,floor);path.lineTo(x+7,top+6);path.closeSubpath()
                grad=QLinearGradient(x,top,x,floor);grad.setColorAt(0,tint(c,210 if on else 18));grad.setColorAt(1,tint(c,35 if on else 0))
                p.setPen(Qt.NoPen);p.setBrush(grad);p.drawPath(path)
                p.setBrush(tint(c,255 if on else 90));p.drawRoundedRect(QRectF(x-10,top-5,20,10),3,3)
                name=("Rosso","Blu","Blu","Viola")[j] if mobile else self.names[i] if self.names else str(i+1)
                p.setPen(QColor(fg if on else muted));p.drawText(QRectF(x-col/2,floor+3,col,20),Qt.AlignCenter,p.fontMetrics().elidedText(name,Qt.ElideRight,int(col-5)))
                self.hits.append((QRectF(rect.x()+j*col,rect.y(),col,rect.height()),-1 if mobile else i))
        if self.view=="Pianta":
            # Pianta dall'alto: rettangoli sono gli ingombri, con fasci verso il centro.
            room=QRectF(18,12,w-36,h-24);p.setPen(QPen(QColor(border),3));p.setBrush(QColor(card));p.drawRoundedRect(room,5,5)
            p.setPen(QPen(tint(border,95),1))
            for k in range(1,8):
                x=room.x()+room.width()*k/8;p.drawLine(QPointF(x,room.top()+3),QPointF(x,room.bottom()-3))
            for k in range(1,5):
                y=room.y()+room.height()*k/5;p.drawLine(QPointF(room.left()+3,y),QPointF(room.right()-3,y))
            def top_fixture(rect,colors,indices,title,face,mobile=False):
                p.setPen(QPen(QColor(border),1.5));p.setBrush(QColor(raised));p.drawRoundedRect(rect,4,4)
                for j,(c,i) in enumerate(zip(colors,indices)):
                    vertical=face in ("left","right");u=(j+.5)/len(colors)
                    x=rect.center().x() if vertical else rect.left()+u*rect.width()
                    y=rect.top()+u*rect.height() if vertical else rect.center().y()
                    dx,dy={"left":(-1,0),"right":(1,0),"down":(0,1),"up":(0,-1)}[face]
                    on=self.mobile_online and self.mobile_on if mobile else self.online and bool(self.mask&(1<<i))
                    distance=min(w*.24,h*.40);width=distance*.45
                    path=QPainterPath();path.moveTo(x,y);path.lineTo(x+dx*distance-dy*width,y+dy*distance+dx*width);path.lineTo(x+dx*distance+dy*width,y+dy*distance-dx*width);path.closeSubpath()
                    grad=QLinearGradient(x,y,x+dx*distance,y+dy*distance);grad.setColorAt(0,tint(c,170 if on else 10));grad.setColorAt(1,tint(c,10 if on else 0))
                    p.setPen(Qt.NoPen);p.setBrush(grad);p.drawPath(path)
                    p.setPen(QPen(tint(c,255 if on else 130),2));p.setBrush(tint(c,220 if on else 50));p.drawEllipse(QPointF(x,y),6,6)
                    hit=QRectF(rect.x(),rect.y()+j*rect.height()/len(colors),rect.width(),rect.height()/len(colors)) if vertical else QRectF(rect.x()+j*rect.width()/len(colors),rect.y(),rect.width()/len(colors),rect.height())
                    self.hits.append((hit,-1 if mobile else i))
                p.setPen(QColor(fg));tx=QRectF(rect.left()-6,rect.bottom()+2,rect.width()+12,18) if face!="up" else QRectF(rect.left(),rect.top()-20,rect.width(),18)
                if vertical:tx=QRectF(rect.left()-35,rect.top()-20,rect.width()+70,18)
                p.drawText(tx,Qt.AlignCenter,title)
            # Cassone 1 sulla parete sinistra, a 90° rispetto a C2 e C3 sulla parete superiore.
            ids=self.order[:2]
            length=min(room.width()*.235,room.height()*.39)
            depth=min(36.,room.height()*.13)
            # Identical width/depth for all three: C1 is the same fixture rotated 90°.
            start=room.left()+room.width()*.31
            top_fixture(QRectF(room.left()+16,room.top()+35,depth,length),[LAMPS[i] for i in ids],ids,"C1","right")
            for j in (1,2):
                ids=self.order[j*2:j*2+2]
                top_fixture(QRectF(start+(j-1)*(length+12),room.top()+16,length,depth),[LAMPS[i] for i in ids],ids,f"C{j+1}","down")
            if self.map_side=="Di fronte":mr=QRectF(room.left()+room.width()*.27,room.bottom()-42,room.width()*.46,30);face="up"
            elif self.map_side=="Sinistra":mr=QRectF(room.left()+10,room.top()+room.height()*.58,32,room.height()*.34);face="right"
            else:mr=QRectF(room.right()-42,room.top()+room.height()*.40,32,room.height()*.49);face="left"
            top_fixture(mr,MOBILE,[-1]*4,"Mobile",face,True)
            fog_marker(QRectF(room.left()+room.width()*.69,room.top()+depth+25,
                              min(148,room.width()*.23),42))
            p.setPen(QColor(muted));p.drawText(QRectF(room.left()+room.width()*.23,room.top()+room.height()*.52,room.width()*.54,25),Qt.AlignCenter,"Pianta schematica · non in scala")
        else:
            cw=(w-24)/3
            for j in range(3):
                ids=self.order[j*2:j*2+2];fixture(QRectF(8+j*cw,7,cw-5,h*.53-9),[LAMPS[i] for i in ids],ids,f"Cassone {j+1}")
            fixture(QRectF(8,h*.58,w-16,h*.22-4),MOBILE,[-1]*4,"Mobile · 4 luci insieme",True)
            fog_w=min(148,max(108,w*.18))
            fog_marker(QRectF(w-fog_w-10,h*.83,fog_w,max(31,min(43,h*.13))))




class FogMachineWidget(QWidget):
    def __init__(self,palette):
        super().__init__();self.colors=palette;self.active=False;self.online=False;self.label="Macchina del fumo";self.mode="Pronta"
        self.setMinimumHeight(118);self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height();bg,card,raised,border,acc,alt,fg,muted=self.colors
        p.setPen(Qt.NoPen);p.setBrush(QColor(bg));p.drawRoundedRect(QRectF(0,0,w,h),12,12)
        body=QRectF(18,h*.42,w*.56,h*.28);nozzle=QRectF(body.right()-10,body.top()+body.height()*.22,22,body.height()*.56)
        active=bool(self.online and self.active)
        glow=QColor(acc if active else border);glow.setAlpha(70 if active else 35)
        p.setPen(QPen(QColor(border),1.2));p.setBrush(QColor(raised if active else card));p.drawRoundedRect(body,12,12)
        p.setBrush(QColor(card));p.drawRoundedRect(nozzle,7,7)
        wheel_r=min(12,h*.09)
        for x in (body.left()+24, body.left()+body.width()*.44):
            p.setBrush(QColor('#0d141d'));p.drawEllipse(QPointF(x,body.bottom()+6),wheel_r,wheel_r)
            p.setBrush(QColor(border));p.drawEllipse(QPointF(x,body.bottom()+6),wheel_r*.42,wheel_r*.42)
        p.setBrush(QColor(acc if active else alt));p.drawEllipse(QPointF(body.left()+20,body.center().y()),5,5)
        p.setPen(QColor(fg));p.drawText(QRectF(body.left()+34,body.top()+7,body.width()-42,18),Qt.AlignLeft|Qt.AlignVCenter,self.label)
        p.setPen(QColor(acc if active else muted));p.drawText(QRectF(body.left()+34,body.top()+26,body.width()-42,18),Qt.AlignLeft|Qt.AlignVCenter,self.mode)
        if self.online:
            plume=QPainterPath();base_x=nozzle.right()-1;base_y=nozzle.center().y()
            plume.moveTo(base_x,base_y)
            plume.cubicTo(base_x+w*.08,base_y-h*.18,base_x+w*.11,base_y-h*.04,base_x+w*.19,base_y-h*.20)
            plume.cubicTo(base_x+w*.24,base_y-h*.30,base_x+w*.31,base_y-h*.18,base_x+w*.34,base_y-h*.28)
            plume.cubicTo(base_x+w*.26,base_y-h*.06,base_x+w*.19,base_y+h*.02,base_x+w*.07,base_y)
            plume.closeSubpath()
            grad=QLinearGradient(base_x,base_y,base_x+w*.33,base_y-h*.22)
            grad.setColorAt(0,tint(acc if active else '#cde9ff',130 if active else 38))
            grad.setColorAt(.55,tint(alt if active else '#e8f4ff',90 if active else 26))
            grad.setColorAt(1,tint('#ffffff',35 if active else 12))
            p.setPen(Qt.NoPen);p.setBrush(grad);p.drawPath(plume)
        status='ONLINE' if self.online else 'OFFLINE'
        badge=QRectF(w-110,16,92,28)
        p.setPen(QPen(QColor(border),1));p.setBrush(QColor(raised if active else card));p.drawRoundedRect(badge,14,14)
        p.setBrush(QColor(acc if active else muted));p.setPen(Qt.NoPen);p.drawEllipse(QPointF(badge.left()+14,badge.center().y()),4.8,4.8)
        p.setPen(QColor(fg if active else muted));p.drawText(badge.adjusted(24,0,-8,0),Qt.AlignVCenter|Qt.AlignLeft,status)


class Scope(QWidget):
    def __init__(self,palette,detail=False):
        super().__init__();self.colors=palette;self.detail=detail;self.frame=None
        self.setMinimumHeight(190 if detail else 106);self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height();bg,card,raised,border,acc,alt,fg,muted=self.colors
        p.setPen(Qt.NoPen);p.setBrush(QColor(bg));p.drawRoundedRect(QRectF(0,0,w,h),8,8)
        f=self.frame;fresh=f is not None and time.monotonic()-f.at<.32
        top=10;bottom=h*(.41 if self.detail else .71);chartw=w-22
        p.setPen(QPen(tint(border,115),1))
        for i in range(4):
            y=top+(bottom-top)*i/3;p.drawLine(QPointF(10,y),QPointF(w-10,y))
        bars=f.spectrum if fresh else ();bw=chartw/max(1,len(bars));p.setPen(Qt.NoPen)
        for i,height in enumerate(bars):
            b=max(1,float(height)*(bottom-top));p.setBrush(QColor(acc if i<len(bars)*.55 else alt))
            p.drawRoundedRect(QRectF(10+i*bw,bottom-b,max(1,bw*.65),b),1.3,1.3)
        if self.detail and fresh:
            def line(values,mid,amp,color):
                if len(values)<2:return
                points=[QPointF(11+i*chartw/(len(values)-1),mid-float(v)*amp) for i,v in enumerate(values)]
                p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor(color),1.45));p.drawPolyline(QPolygonF(points))
            line(f.wave,h*.54,h*.1,alt)
            line([min(1,v[0]) for v in f.history],h*.82,h*.17,acc)
            line([min(1,v[1]) for v in f.history],h*.82,h*.17,"#ffb566")
        # VU riportato in dBFS, distinto dall'energia normalizzata dall'AGC.
        db=20*math.log10(max(.000001,f.rms)) if fresh else -120
        v=max(0,min(1,(db+60)/60));p.setPen(Qt.NoPen);p.setBrush(QColor(raised))
        p.drawRoundedRect(QRectF(11,h-15,chartw,5),2,2);p.setBrush(QColor(acc))
        p.drawRoundedRect(QRectF(11,h-15,chartw*v,5),2,2)


def stylesheet(c):
    bg,card,raised,border,acc,alt,fg,muted=c
    return """
    QWidget {background: BGC; color: FG; font-size: 13px;}
    QMainWindow, QStackedWidget, QScrollArea, QWidget#page {background: BGC;}
    QFrame#panel {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 CARD,stop:1 BGC);border:1px solid EDGE; border-radius:14px;}
    QFrame#panel:hover {border-color:EDGE;}
    QFrame#panel QLabel {background:transparent;}
    QFrame#panel QLabel[kind="badge"] {color:ACC;background:RAISED;border-radius:8px;padding:4px 8px;}
    QWidget#side, QWidget#side QLabel, QWidget#brand {background: CARD;}
    QLabel {background: transparent;}
    QLabel[kind="title"] {font-size:27px;font-weight:700;}
    QLabel[kind="h"] {font-size:17px;font-weight:650;}
    QLabel[kind="wordmark"] {font-size:22px;font-weight:750;letter-spacing:2px;}
    QLabel[kind="muted"] {color:MUT;}
    QLabel[kind="badge"] {color:ACC;background:RAISED;border-radius:8px;padding:4px 8px;font-weight:600;}
    QPushButton,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit,QTabBar::tab,QToolButton {
      background:RAISED; border:1px solid EDGE; border-radius:7px; padding:7px 10px; color:FG;}
    QPushButton:hover,QToolButton:hover,QTabBar::tab:hover {border-color:ACC;background:CARD;}
    QPushButton:pressed,QPushButton:checked,QTabBar::tab:selected {border-color:ACC;color:ACC;}
    QPushButton[kind="segment"] {font-weight:650;min-height:26px;}
    QPushButton[kind="segment"]:checked {color:BGC;background:ACC;border-color:ACC;font-weight:750;}
    QPushButton[kind="accent"] {color:BGC;background:ACC;border-color:ACC;font-weight:700;}
    QPushButton[kind="accent"]:hover {background:ACC;border:1px solid FG;}
    QPushButton[kind="off"] {background:#532635;color:#ffc6cf;border:1px solid #914357;font-weight:750;}
    QPushButton[kind="nav"] {background:transparent;text-align:left;border:1px solid transparent;padding:9px 10px;}
    QPushButton[kind="nav"]:checked {background:RAISED;border-color:EDGE;color:ACC;}
    QPushButton[kind="nav"]:hover {background:RAISED;}
    QPushButton:disabled,QComboBox:disabled {color:MUT;}
    QPushButton[kind="accent"]:disabled {background:RAISED;color:ACC;border-color:EDGE;}
    QToolTip {color:FG;background:RAISED;border:1px solid EDGE;padding:4px;}
    QComboBox::drop-down {width:20px;border:0;}
    QSlider::groove:horizontal {height:4px;border-radius:2px;background:EDGE;}
    QSlider::sub-page:horizontal {background:ACC;border-radius:2px;}
    QSlider::handle:horizontal {background:ACC;width:12px;margin:-4px 0;border-radius:6px;}
    QProgressBar {background:RAISED;border:0;border-radius:3px;height:5px;}
    QProgressBar::chunk {background:ACC;border-radius:3px;}
    QTableWidget,QListWidget,QComboBox QAbstractItemView {background:CARD;alternate-background-color:RAISED;
      border:1px solid EDGE; border-radius:6px;gridline-color:EDGE;selection-background-color:RAISED;selection-color:ACC;}
    QHeaderView::section {background:RAISED;color:MUT;padding:5px;border:0;}
    QTabWidget::pane,QScrollArea {border:0;} QTabBar::tab {margin-right:5px;}
    QScrollBar:vertical {background:BGC;width:9px;} QScrollBar::handle:vertical {background:EDGE;min-height:20px;border-radius:4px;}
    QSplitter::handle {background:EDGE;}
    """.replace("BGC",bg).replace("CARD",card).replace("RAISED",raised).replace("EDGE",border).replace("ACC",acc).replace("MUT",muted).replace("FG",fg)
