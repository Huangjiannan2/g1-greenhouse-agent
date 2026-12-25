from __future__ import annotations
import math
from pathlib import Path
from .model import Vec2
class RecordingUnavailable(RuntimeError): pass
class DualViewRecorder:
    """Top-down + ego schematic MP4; not an RTX camera recording."""
    def __init__(self,path,config):
        try:
            import imageio.v2 as imageio, numpy as np
            from PIL import Image,ImageDraw
        except ImportError as exc: raise RecordingUnavailable("录像依赖缺失: python -m pip install -e .[video]") from exc
        self._imageio=imageio; self._np=np; self._image=Image; self._draw=ImageDraw; self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.width=int(config.get("width",1280)); self.height=int(config.get("height",480)); self.frame_every=max(1,int(config.get("frame_every",3))); self._calls=0; self.frames=0
        self._writer=imageio.get_writer(self.path,fps=int(config.get("fps",10)),codec="libx264",quality=7,macro_block_size=None)
    def capture(self,world,path=None):
        self._calls+=1
        if (self._calls-1)%self.frame_every: return
        self._writer.append_data(self._np.asarray(self._render(world,path or []))); self.frames+=1
    def _render(self,world,path):
        image=self._image.new("RGB",(self.width,self.height),"#101820"); tw=int(self.width*.625); top=self._image.new("RGB",(tw,self.height),"#edf3e8"); ego=self._image.new("RGB",(self.width-tw,self.height),"#b8d9ed")
        self._render_top(top,world,path); self._render_ego(ego,world); image.paste(top,(0,0)); image.paste(ego,(tw,0)); self._draw.Draw(image).line((tw,0,tw,self.height),fill="white",width=2); return image
    def _render_top(self,image,world,path):
        d=self._draw.Draw(image); mx,my=35,45; xmin,ymin,xmax,ymax=world.bounds; scale=min((image.width-2*mx)/(xmax-xmin),(image.height-2*my)/(ymax-ymin))
        def p(v): return mx+(v.x-xmin)*scale,image.height-my-(v.y-ymin)*scale
        d.text((14,10),f"TOP / truth geometry   t={world.time:.1f}s",fill="#17231b")
        for x in range(math.ceil(xmin),math.floor(xmax)+1): d.line((*p(Vec2(x,ymin)),*p(Vec2(x,ymax))),fill="#d8e2d4")
        for y in range(math.ceil(ymin),math.floor(ymax)+1): d.line((*p(Vec2(xmin,y)),*p(Vec2(xmax,y))),fill="#d8e2d4")
        if len(path)>1: d.line([p(v) for v in path],fill="#2185d0",width=3)
        for o in world.obstacles.values():
            c=p(o.position); hx,hy=o.half_extents.x*scale,o.half_extents.y*scale; d.rectangle((c[0]-hx,c[1]-hy,c[0]+hx,c[1]+hy),fill="#e67e22" if o.dynamic else "#8ba66f",outline="#4c5b43")
        for t in world.tomatoes.values():
            if t.status not in {"plant","released"}: continue
            c=p(t.position); r=max(5,t.radius*scale); d.ellipse((c[0]-r,c[1]-r,c[0]+r,c[1]+r),fill="#d93636" if t.is_ripe else "#63a844",outline="#5a2727")
        for b in world.baskets.values():
            c=p(b.position); hx,hy=b.half_extents.x*scale,b.half_extents.y*scale; d.rectangle((c[0]-hx,c[1]-hy,c[0]+hx,c[1]+hy),outline="#8b5a2b",width=4); d.text((c[0]-25,c[1]+hy+3),b.id,fill="#543712")
        c=p(world.charger); d.rectangle((c[0]-15,c[1]-15,c[0]+15,c[1]+15),fill="#f1c40f",outline="#806c10")
        c=p(world.robot.position); r=max(8,world.robot.radius*scale); d.ellipse((c[0]-r,c[1]-r,c[0]+r,c[1]+r),fill="#273c75",outline="white",width=2)
        end=p(world.robot.position+Vec2(math.cos(world.robot.heading),math.sin(world.robot.heading))*.45); d.line((*c,*end),fill="#273c75",width=3); d.text((c[0]+10,c[1]-20),"G1",fill="#17234a"); d.text((14,image.height-22),f"holding={world.robot.holding} charging={world.robot.charging}",fill="#17231b")
    def _render_ego(self,image,world):
        d=self._draw.Draw(image); horizon=int(image.height*.43); d.rectangle((0,horizon,image.width,image.height),fill="#789262"); d.text((14,10),"EGO / schematic projection",fill="#17231b")
        robot=world.robot.position; f=Vec2(math.cos(world.robot.heading),math.sin(world.robot.heading)); side=Vec2(-f.y,f.x); focal=image.width*.85; visible=[]
        for t in world.tomatoes.values():
            if t.status!="plant": continue
            delta=t.position-robot; forward=delta.x*f.x+delta.y*f.y; lateral=delta.x*side.x+delta.y*side.y
            if forward>.25: visible.append((forward,lateral,t))
        for forward,lateral,t in sorted(visible,reverse=True,key=lambda v:v[0]):
            x=image.width/2+lateral/forward*focal
            if not -50<x<image.width+50: continue
            r=max(4,min(90,t.radius/forward*focal)); y=horizon+.65/forward*focal; d.ellipse((x-r,y-r,x+r,y+r),fill="#d93636" if t.is_ripe else "#63a844",outline="white",width=2); d.text((x-25,y+r+3),t.id,fill="white")
        if not visible: d.text((25,horizon+30),"No fruit in forward schematic view",fill="white")
        d.text((14,image.height-40),f"pos=({robot.x:.2f},{robot.y:.2f})",fill="white"); d.text((14,image.height-22),f"holding={world.robot.holding}",fill="white")
    def close(self):
        if self._writer is not None: self._writer.close(); self._writer=None
    def metadata(self): return {"path":str(self.path),"frames":self.frames,"views":["top_down","ego_schematic"],"note":"轻量后端示意图，不是 Isaac RTX 相机画面"}
