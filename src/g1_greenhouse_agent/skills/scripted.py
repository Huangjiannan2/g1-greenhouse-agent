from __future__ import annotations
from ..astar import plan_world_path
from ..geometry import segment_intersects_obstacle
from .base import Condition,Skill,SkillResult,SkillStatus

class NavigationSkill(Skill):
    preconditions_spec=("目标点有效",); postconditions_spec=("机器人与目标点距离 <= navigation_tolerance",)
    def __init__(self,context,**params):
        super().__init__(context,**params); self._path=None; self._index=0; self._replans=0; self._wait_count=0; self._last_replan_time=-1e9
    def goal(self): raise NotImplementedError
    def _goal_reached(self): return self.context.backend.snapshot().robot.position.distance_to(self.goal())<=float(self.context.config["mission"]["navigation_tolerance"])
    def _plan(self,replan=False):
        state=self.context.backend.snapshot(); grid=self.context.config["grid"]
        result=plan_world_path(state,self.goal(),float(grid["resolution"]),float(state.robot.radius),bool(grid.get("smooth_path",True)))
        if not result.ok:
            return SkillResult.failed(result.code,f"A* 无法到达 {self.goal().as_list()}",any(o.dynamic for o in state.obstacles.values()),expanded=result.expanded,goal=self.goal().as_list())
        self._path=result.path; self._index=1 if len(result.path)>1 else 0; self.context.last_path=list(result.path)
        if replan:
            self._replans+=1; self._last_replan_time=state.time; self.context.metrics["replans"]=self.context.metrics.get("replans",0)+1
        self.context.logger.emit("REPLAN" if replan else "PATH_PLANNED","动态障碍触发 A* 重规划" if replan else "A* 路径规划完成",state.time,{"skill":self.name,"goal":self.goal().as_list(),"waypoints":[p.as_list() for p in result.path],"expanded":result.expanded,"replan_index":self._replans})
    def _dynamic_path_conflict(self):
        if not self._path: return False
        state=self.context.backend.snapshot()
        if state.time-self._last_replan_time<0.4: return False
        remaining=[state.robot.position]+self._path[self._index:]
        return any(o.dynamic and any(segment_intersects_obstacle(a,b,o,state.robot.radius) for a,b in zip(remaining,remaining[1:])) for o in state.obstacles.values())
    def _wait_or_fail(self,failure):
        state=self.context.backend.snapshot(); code=failure.failure.code
        dynamic=any(o.dynamic for o in state.obstacles.values())
        limit=int(self.context.config["mission"].get("dynamic_wait_limit",40))
        if dynamic and code in {"START_BLOCKED","GOAL_BLOCKED","NO_PATH"} and self._wait_count<limit:
            self._wait_count+=1; self._path=None; self.context.backend.wait()
            self.context.metrics["dynamic_waits"]=self.context.metrics.get("dynamic_waits",0)+1
            self.context.logger.emit("DYNAMIC_WAIT","暂时无可行路径，等待动态障碍离开",state.time,{"skill":self.name,"cause":code,"wait_count":self._wait_count},"WARNING")
            return SkillResult.running(waiting_for_dynamic_obstacle=True,cause=code)
        return failure
    def _run(self):
        if self._goal_reached(): return SkillResult.succeeded(goal=self.goal().as_list())
        if self._path is None or self._dynamic_path_conflict():
            failure=self._plan(replan=self._path is not None)
            if failure: return self._wait_or_fail(failure)
        while self._index<len(self._path)-1 and self.context.backend.snapshot().robot.position.distance_to(self._path[self._index])<=.08: self._index+=1
        self._index=min(self._index,len(self._path)-1); waypoint=self._path[self._index]; motion=self.context.backend.move_step(waypoint)
        if not motion.ok:
            now=self.context.backend.snapshot().time
            if motion.code=="DYNAMIC_OBSTACLE" and now-self._last_replan_time<0.4:
                self.context.backend.wait(); self.context.metrics["dynamic_waits"]=self.context.metrics.get("dynamic_waits",0)+1
                return SkillResult.running(waiting_for_dynamic_obstacle=True,cooldown=True)
            limit=int(self.context.config["mission"]["blocked_replan_limit"])
            if self._replans>=limit: return SkillResult.failed("REPLAN_LIMIT_EXCEEDED","动态重规划次数超过上限",limit=limit,obstacle=motion.details)
            failure=self._plan(replan=True)
            if failure: return self._wait_or_fail(failure)
            return SkillResult.running(replanned=True,blocked_by=motion.details)
        self._wait_count=0
        if self._goal_reached(): return SkillResult.succeeded(goal=self.goal().as_list())
        return SkillResult.running(waypoint=waypoint.as_list(),path_index=self._index,path_length=len(self._path))
    def postconditions(self): return [Condition("goal_reached",self._goal_reached(),"NAVIGATION_INCOMPLETE",details={"goal":self.goal().as_list()})]

class NavigateToRowSkill(NavigationSkill):
    name="navigate_to_row"
    def goal(self): return self.context.backend.snapshot().row_entry

class ApproachTomatoSkill(NavigationSkill):
    name="approach_tomato"; preconditions_spec=("已选择成熟目标","目标仍在植株上","夹爪为空")
    def preconditions(self):
        s=self.context.backend.snapshot(); t=s.tomatoes.get(self.context.target_id or "")
        return [Condition("target_selected",t is not None,"TARGET_NOT_FOUND"),Condition("target_ripe_on_plant",bool(t and t.is_ripe and t.status=="plant"),"TARGET_NOT_PICKABLE"),Condition("gripper_empty",s.robot.holding is None,"GRIPPER_OCCUPIED")]
    def goal(self): return self.context.backend.snapshot().tomatoes[self.context.target_id or ""].approach

class TransportToBasketSkill(NavigationSkill):
    name="transport_to_basket"; preconditions_spec=("夹爪持有目标","收集筐存在"); postconditions_spec=("到达收集筐接近点","运输途中未丢失目标")
    def preconditions(self):
        s=self.context.backend.snapshot()
        if self.context.basket_id is None: self.context.basket_id=next(iter(s.baskets),None)
        return [Condition("holding_target",s.robot.holding==self.context.target_id,"NOT_HOLDING_TARGET"),Condition("basket_exists",self.context.basket_id in s.baskets,"BASKET_NOT_FOUND")]
    def goal(self): return self.context.backend.snapshot().baskets[self.context.basket_id or ""].approach
    def postconditions(self):
        s=self.context.backend.snapshot(); return super().postconditions()+[Condition("target_not_lost",s.robot.holding==self.context.target_id,"TARGET_LOST")]

class ReturnToChargerSkill(NavigationSkill):
    name="return_to_charger"; preconditions_spec=("夹爪为空","充电区位置有效"); postconditions_spec=("机器人位于充电区","charging=true")
    def preconditions(self): return [Condition("gripper_empty",self.context.backend.snapshot().robot.holding is None,"GRIPPER_OCCUPIED")]
    def goal(self): return self.context.backend.snapshot().charger
    def _run(self):
        result=super()._run()
        if result.status!=SkillStatus.SUCCESS: return result
        docked=self.context.backend.dock()
        if not docked.ok: return SkillResult.failed(docked.code,docked.message,True,**docked.details)
        self.context.logger.emit("ROBOT_DOCKED","机器人已返回充电区",self.context.backend.snapshot().time,docked.details)
        return SkillResult.succeeded(charging=True)
    def postconditions(self):
        s=self.context.backend.snapshot(); return [Condition("at_charger",self._goal_reached(),"ROBOT_NOT_AT_CHARGER"),Condition("charging",s.robot.charging,"DOCKING_NOT_CONFIRMED")]

class ScanTomatoSkill(Skill):
    name="scan_tomato"; preconditions_spec=("机器人位于巡检扫描位","夹爪为空"); postconditions_spec=("target_id 指向可见、成熟且仍在植株上的番茄",)
    def preconditions(self):
        s=self.context.backend.snapshot(); return [Condition("at_scan_pose",s.robot.position.distance_to(s.row_entry)<=1.0,"NOT_AT_SCAN_POSE"),Condition("gripper_empty",s.robot.holding is None,"GRIPPER_OCCUPIED")]
    def _run(self):
        obs=self.context.backend.scan(); self.context.logger.emit("SCAN_OBSERVATION","完成真值+几何扫描",self.context.backend.snapshot().time,{"detections":list(obs.detections),"occluded_count":obs.occluded_count,"out_of_range_count":obs.out_of_range_count})
        ripe=[d for d in obs.detections if d.ripeness=="ripe"]
        if not ripe:
            code="TARGET_OCCLUDED" if obs.occluded_count else "NO_RIPE_TARGET"
            return SkillResult.failed(code,"可见范围内没有成熟目标；未成熟/遮挡目标不会被选中",code=="TARGET_OCCLUDED",occluded_count=obs.occluded_count,visible_unripe=sum(d.ripeness=="unripe" for d in obs.detections))
        selected=min(ripe,key=lambda d:d.distance); self.context.target_id=selected.target_id
        return SkillResult.succeeded(target_id=selected.target_id,confidence=selected.confidence,rejected_unripe=sum(d.ripeness=="unripe" for d in obs.detections))
    def postconditions(self):
        t=self.context.backend.snapshot().tomatoes.get(self.context.target_id or "")
        return [Condition("ripe_target_selected",bool(t and t.is_ripe and t.status=="plant"),"INVALID_TARGET_SELECTION")]

class PickTomatoSkill(Skill):
    name="pick_tomato"; preconditions_spec=("目标成熟且在植株上","目标在机械臂可达范围内","视线无遮挡","夹爪为空"); postconditions_spec=("robot.holding == target_id","tomato.status == held")
    def preconditions(self):
        s=self.context.backend.snapshot(); t=s.tomatoes.get(self.context.target_id or ""); reach=float(self.context.config["robot"]["reach"])
        return [Condition("ripe_target_on_plant",bool(t and t.is_ripe and t.status=="plant"),"TARGET_NOT_PICKABLE"),Condition("target_in_reach",bool(t and s.robot.position.distance_to(t.position)<=reach),"TARGET_OUT_OF_REACH",True),Condition("visible_from_gripper",bool(t and self.context.backend.line_of_sight(s.robot.position,t.position)),"TARGET_OCCLUDED",True),Condition("gripper_empty",s.robot.holding is None,"GRIPPER_OCCUPIED")]
    def _run(self):
        r=self.context.backend.grasp(self.context.target_id or ""); self.context.logger.emit("GRASP_ATTEMPT",r.message or r.code,self.context.backend.snapshot().time,{"ok":r.ok,"code":r.code,**r.details},"INFO" if r.ok else "WARNING")
        if not r.ok: return SkillResult.failed(r.code,r.message or r.code,r.code in {"GRASP_FAILED","TARGET_OCCLUDED"},**r.details)
        return SkillResult.succeeded(target_id=self.context.target_id)
    def postconditions(self):
        s=self.context.backend.snapshot(); t=s.tomatoes.get(self.context.target_id or "")
        return [Condition("target_held",s.robot.holding==self.context.target_id and bool(t and t.status=="held"),"GRASP_POSTCONDITION_FAILED")]

class PlaceTomatoSkill(Skill):
    name="place_tomato"; preconditions_spec=("夹爪持有目标","收集筐可达","收集筐容量未占满"); postconditions_spec=("目标已释放","夹爪为空；是否入筐由独立技能验证")
    def preconditions(self):
        s=self.context.backend.snapshot(); b=s.baskets.get(self.context.basket_id or ""); reach=float(self.context.config["robot"]["reach"])
        return [Condition("holding_target",s.robot.holding==self.context.target_id,"NOT_HOLDING_TARGET"),Condition("basket_exists",b is not None,"BASKET_NOT_FOUND"),Condition("basket_in_reach",bool(b and s.robot.position.distance_to(b.position)<=reach),"BASKET_OUT_OF_REACH"),Condition("basket_has_capacity",bool(b and not b.occupied),"BASKET_OCCUPIED",details={"contents":list(b.contents) if b else []})]
    def _run(self):
        r=self.context.backend.place(self.context.basket_id or ""); self.context.logger.emit("PLACE_ATTEMPT",r.message or r.code,self.context.backend.snapshot().time,{"ok":r.ok,"code":r.code,**r.details},"INFO" if r.ok else "WARNING")
        if not r.ok: return SkillResult.failed(r.code,r.message or r.code,r.code=="PLACE_FAILED",**r.details)
        return SkillResult.succeeded(target_id=self.context.target_id)
    def postconditions(self):
        s=self.context.backend.snapshot(); t=s.tomatoes.get(self.context.target_id or "")
        return [Condition("released_and_gripper_empty",s.robot.holding is None and bool(t and t.status=="released"),"RELEASE_POSTCONDITION_FAILED")]

class VerifyPlacementSkill(Skill):
    name="verify_placement"; preconditions_spec=("target_id 和 basket_id 已确定","目标已释放"); postconditions_spec=("目标几何位置在筐内","目标登记到 basket.contents","夹爪为空")
    def preconditions(self):
        s=self.context.backend.snapshot(); t=s.tomatoes.get(self.context.target_id or "")
        return [Condition("identifiers_known",self.context.target_id in s.tomatoes and self.context.basket_id in s.baskets,"VERIFICATION_CONTEXT_MISSING"),Condition("target_released",bool(t and t.status=="released"),"TARGET_NOT_RELEASED")]
    def _run(self):
        r=self.context.backend.verify_placement(self.context.target_id or "",self.context.basket_id or ""); self.context.logger.emit("PLACEMENT_VERIFICATION",r.message or r.code,self.context.backend.snapshot().time,{"ok":r.ok,"code":r.code,**r.details},"INFO" if r.ok else "ERROR")
        if not r.ok: return SkillResult.failed(r.code,r.message or r.code,False,**r.details)
        return SkillResult.succeeded(geometry_verified=True)
    def postconditions(self):
        s=self.context.backend.snapshot(); t=s.tomatoes[self.context.target_id or ""]; b=s.baskets[self.context.basket_id or ""]
        return [Condition("geometry_and_registry_match",b.contains(t.position) and t.id in b.contents and t.status=="in_basket" and s.robot.holding is None,"PLACEMENT_POSTCONDITION_FAILED")]

SKILL_REGISTRY={s.name:s for s in (NavigateToRowSkill,ScanTomatoSkill,ApproachTomatoSkill,PickTomatoSkill,TransportToBasketSkill,PlaceTomatoSkill,VerifyPlacementSkill,ReturnToChargerSkill)}
def create_skill(name,context,**params):
    if name not in SKILL_REGISTRY: raise KeyError(f"未知技能: {name}")
    return SKILL_REGISTRY[name](context,**params)
def skill_contracts(): return [{"name":s.name,"preconditions":list(s.preconditions_spec),"postconditions":list(s.postconditions_spec)} for s in SKILL_REGISTRY.values()]
