from __future__ import annotations
from typing import Any
from ..geometry import angle_to,has_line_of_sight,segment_intersects_obstacle
from ..model import Detection,OperationResult,ScanObservation,Vec2
from ..scenario import build_world
from .base import Backend

class LightweightBackend(Backend):
    """Deterministic kinematic backend with truth + geometry, not learned perception."""
    def __init__(self,config: dict[str,Any]):
        self.config=config; self._world=build_world(config)
        self._dt=float(config["simulation"]["dt"]); self._speed=float(config["robot"]["speed"]); self._reach=float(config["robot"]["reach"]); self._scan_range=float(config["simulation"]["scan_range"])
        self._injection=config.get("failure_injection",{}); self._grasp_failures_left=int(self._injection.get("grasp_failures",0)); self._place_failures_left=int(self._injection.get("place_failures",0))
    def snapshot(self): return self._world.clone()
    def _advance(self):
        xmin,ymin,xmax,ymax=self._world.bounds
        for o in self._world.obstacles.values():
            if not o.dynamic: continue
            p=o.position+o.velocity*self._dt; v=o.velocity; hx,hy=o.half_extents.x,o.half_extents.y
            if p.x-hx<xmin or p.x+hx>xmax: v=Vec2(-v.x,v.y); p=Vec2(max(xmin+hx,min(xmax-hx,p.x)),p.y)
            if p.y-hy<ymin or p.y+hy>ymax: v=Vec2(v.x,-v.y); p=Vec2(p.x,max(ymin+hy,min(ymax-hy,p.y)))
            o.position,o.velocity=p,v
        self._world.tick+=1; self._world.time=round(self._world.time+self._dt,9)
    def scan(self):
        state=self._world; detections=[]; occluded=out_of_range=0; obstacles=list(state.obstacles.values())
        for t in state.tomatoes.values():
            if t.status!="plant": continue
            distance=state.robot.position.distance_to(t.position)
            if distance>self._scan_range: out_of_range+=1; continue
            if not has_line_of_sight(state.robot.position,t.position,obstacles): occluded+=1; continue
            detections.append(Detection(t.id,t.position,t.ripeness,.99 if t.is_ripe else .98,distance))
        self._advance(); return ScanObservation(tuple(detections),occluded,out_of_range)
    def move_step(self,waypoint):
        robot=self._world.robot; delta=waypoint-robot.position; distance=delta.length()
        if distance<1e-9: self._advance(); return OperationResult(True,"ARRIVED")
        candidate=robot.position+delta.normalized()*min(distance,self._speed*self._dt)
        for o in self._world.obstacles.values():
            if o.blocks_motion and segment_intersects_obstacle(robot.position,candidate,o,robot.radius):
                self._advance(); return OperationResult(False,"DYNAMIC_OBSTACLE" if o.dynamic else "STATIC_OBSTACLE",f"运动被 {o.id} 阻挡",{"obstacle_id":o.id})
        robot.position=candidate; robot.heading=angle_to(robot.position,waypoint); robot.charging=False; self._advance()
        return OperationResult(True,"ARRIVED" if robot.position.distance_to(waypoint)<1e-6 else "MOVING")
    def wait(self): self._advance()
    def grasp(self,target_id):
        robot=self._world.robot; t=self._world.tomatoes.get(target_id)
        if t is None: return OperationResult(False,"TARGET_NOT_FOUND",target_id)
        if robot.holding is not None: return OperationResult(False,"GRIPPER_OCCUPIED",robot.holding)
        if t.status!="plant" or not t.is_ripe: return OperationResult(False,"TARGET_NOT_PICKABLE",target_id)
        if robot.position.distance_to(t.position)>self._reach: return OperationResult(False,"TARGET_OUT_OF_REACH",target_id)
        if not self.line_of_sight(robot.position,t.position): self._advance(); return OperationResult(False,"TARGET_OCCLUDED",target_id)
        self._advance()
        if self._grasp_failures_left>0:
            self._grasp_failures_left-=1; return OperationResult(False,"GRASP_FAILED","故障注入：夹爪闭合后目标滑脱",{"remaining_injected_failures":self._grasp_failures_left})
        robot.holding=target_id; t.status="held"; t.position=robot.position; return OperationResult(True,"GRASPED",details={"target_id":target_id})
    def place(self,basket_id):
        robot=self._world.robot; basket=self._world.baskets.get(basket_id)
        if basket is None: return OperationResult(False,"BASKET_NOT_FOUND",basket_id)
        if robot.holding is None: return OperationResult(False,"NOT_HOLDING_TARGET")
        if basket.occupied: return OperationResult(False,"BASKET_OCCUPIED",f"{basket_id} 已有 {len(basket.contents)} 个物体",{"contents":list(basket.contents)})
        if robot.position.distance_to(basket.position)>self._reach: return OperationResult(False,"BASKET_OUT_OF_REACH",basket_id)
        target_id=robot.holding; self._advance()
        if self._place_failures_left>0: self._place_failures_left-=1; return OperationResult(False,"PLACE_FAILED","故障注入：释放动作未完成，目标仍由夹爪持有")
        offset=Vec2.from_value(self._injection.get("placement_offset",[0,0])); t=self._world.tomatoes[target_id]
        t.position=basket.position+offset; t.status="released"; robot.holding=None
        return OperationResult(True,"RELEASED",details={"target_id":target_id,"position":t.position.as_list()})
    def verify_placement(self,target_id,basket_id):
        t=self._world.tomatoes[target_id]; basket=self._world.baskets[basket_id]; self._advance()
        inside=basket.contains(t.position); released=t.status=="released"; robot_clear=self._world.robot.holding is None
        if not(inside and released and robot_clear): return OperationResult(False,"PLACEMENT_NOT_VERIFIED","几何真值未同时满足：目标在筐内、已释放、夹爪为空",{"inside_basket":inside,"released":released,"gripper_empty":robot_clear,"target_position":t.position.as_list()})
        if target_id not in basket.contents:
            if basket.occupied: return OperationResult(False,"BASKET_OCCUPIED",basket_id)
            basket.contents.append(target_id)
        t.status="in_basket"; return OperationResult(True,"PLACEMENT_VERIFIED",details={"target_id":target_id,"basket_id":basket_id})
    def dock(self):
        distance=self._world.robot.position.distance_to(self._world.charger); self._advance()
        if distance>float(self.config["simulation"]["dock_tolerance"]): return OperationResult(False,"DOCKING_FAILED",details={"distance":distance})
        self._world.robot.charging=True; return OperationResult(True,"CHARGING")
    def line_of_sight(self,start,end): return has_line_of_sight(start,end,list(self._world.obstacles.values()))
    def metadata(self): return {"backend":"lightweight","model":"deterministic_kinematic_truth_geometry","physics":False}
