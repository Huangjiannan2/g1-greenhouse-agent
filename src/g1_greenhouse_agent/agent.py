from __future__ import annotations
from enum import Enum
from .events import EventLogger
from .model import MissionResult
from .planning.planner import CANONICAL_PLAN,PlanningError,build_planner
from .skills.base import SkillContext,SkillStatus
from .skills.scripted import create_skill
class TaskState(str,Enum):
    INIT="INIT"; NAVIGATE_TO_ROW="NAVIGATE_TO_ROW"; SCAN_TOMATO="SCAN_TOMATO"; APPROACH_TOMATO="APPROACH_TOMATO"; PICK_TOMATO="PICK_TOMATO"; TRANSPORT_TO_BASKET="TRANSPORT_TO_BASKET"; PLACE_TOMATO="PLACE_TOMATO"; VERIFY_PLACEMENT="VERIFY_PLACEMENT"; RETURN_TO_CHARGER="RETURN_TO_CHARGER"; DONE="DONE"; FAILED="FAILED"
STATE_FOR_SKILL={name:getattr(TaskState,name.upper()) for name in CANONICAL_PLAN}
class MissionAgent:
    """High-level planner + validated task state machine, shared by all backends."""
    def __init__(self,backend,config,logger=None,mode="rule"):
        self.backend=backend; self.config=config; self.logger=logger or EventLogger(); self.context=SkillContext(backend,self.logger,config); self.mode=mode; self.planner=build_planner(config,mode,self.logger)
        self.state=TaskState.INIT; self.steps=0; self.successful_skills=[]; self._queue=[]; self._retry_step=None; self._current_step=None; self._current_skill=None; self._attempt=0; self._started=False; self._result=None
    @property
    def done(self): return self.state in {TaskState.DONE,TaskState.FAILED}
    def _set_state(self,state):
        if state==self.state: return
        previous=self.state; self.state=state; self.logger.emit("STATE_CHANGED",f"{previous.value} -> {state.value}",self.backend.snapshot().time,{"from":previous.value,"to":state.value})
    def start(self):
        if self._started: return
        self._started=True; state=self.backend.snapshot(); self.logger.emit("MISSION_STARTED","G1 温室巡检采摘任务开始",state.time,{"seed":self.config.get("seed"),"mode":self.mode,"backend":self.backend.metadata(),"robot":state.robot.position.as_list()})
        try:
            self._queue=self.planner.plan(state); self.logger.emit("PLAN_CREATED","高层计划已生成",state.time,{"planner":self.planner.__class__.__name__,"reactive":self.planner.reactive,"steps":[s.skill for s in self._queue]})
        except PlanningError as exc: self._finish(False,exc.code,str(exc))
    def _next_step(self):
        if self._retry_step is not None: step=self._retry_step; self._retry_step=None; return step
        if self.planner.reactive: return self.planner.next_step(self.backend.snapshot(),self.successful_skills)
        return self._queue.pop(0) if self._queue else None
    def step(self):
        if self.done: return None
        self.start()
        if self.done: return None
        if self._current_skill is None:
            try: self._current_step=self._next_step()
            except PlanningError as exc: self._finish(False,exc.code,str(exc)); return None
            if self._current_step is None:
                if self.successful_skills==list(CANONICAL_PLAN): self._finish(True)
                else: self._finish(False,"PLAN_EXHAUSTED","计划已耗尽，但任务状态机尚未完成")
                return None
            self._set_state(STATE_FOR_SKILL[self._current_step.skill]); self._current_skill=create_skill(self._current_step.skill,self.context,**self._current_step.params); self._attempt+=1
        result=self._current_skill.execute(); self.steps+=1; self.context.metrics["skill_executions"]=self.steps
        if result.status==SkillStatus.RUNNING:
            if self.steps>=int(self.config["simulation"]["max_steps"]): self._finish(False,"STEP_LIMIT","超过 simulation.max_steps")
            return result
        if result.status==SkillStatus.FAILURE:
            failure=result.failure; max_attempts=int(self.config["mission"]["max_skill_attempts"])
            if failure.retryable and self._attempt<max_attempts:
                self.logger.emit("SKILL_RETRY",f"重试 {self._current_step.skill} ({self._attempt+1}/{max_attempts})",self.backend.snapshot().time,{"skill":self._current_step.skill,"failure_code":failure.code,"next_attempt":self._attempt+1},"WARNING")
                self._retry_step=self._current_step; self._current_skill=None; self.backend.wait(); return result
            self._finish(False,failure.code,failure.message); return result
        completed=self._current_step.skill; self.successful_skills.append(completed); self.context.metrics["completed_skills"]=len(self.successful_skills); self._current_skill=None; self._current_step=None; self._attempt=0
        if completed=="return_to_charger": self._finish(True)
        return result
    def _finish(self,success,failure_code=None,message=None):
        if self.done: return
        self._set_state(TaskState.DONE if success else TaskState.FAILED); self.context.metrics.setdefault("replans",0); self.context.metrics["planning_calls"]=getattr(self.planner,"planning_calls",1); self.context.metrics["event_count"]=len(self.logger.events)+1
        state=self.backend.snapshot(); self._result=MissionResult(success,self.state.value,failure_code,message,self.steps,state.time,self.context.target_id,self.context.basket_id,dict(self.context.metrics),state)
        self.logger.emit("MISSION_FINISHED","任务成功" if success else f"任务失败: {failure_code}",state.time,self._result.summary(),"INFO" if success else "ERROR")
    def run(self):
        self.start(); max_steps=int(self.config["simulation"]["max_steps"])
        while not self.done and self.steps<=max_steps: self.step()
        if not self.done: self._finish(False,"STEP_LIMIT","超过 simulation.max_steps")
        return self._result
