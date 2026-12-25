from __future__ import annotations
from abc import ABC,abstractmethod
from dataclasses import dataclass,field
from enum import Enum
from typing import Any
from ..backend.base import Backend
from ..events import EventLogger
from ..model import Vec2
class SkillStatus(str,Enum): SUCCESS="SUCCESS"; RUNNING="RUNNING"; FAILURE="FAILURE"
@dataclass(frozen=True)
class FailureReason:
    code: str; message: str; retryable: bool=False; details: dict[str,Any]=field(default_factory=dict)
@dataclass(frozen=True)
class SkillResult:
    status: SkillStatus; failure: FailureReason|None=None; data: dict[str,Any]=field(default_factory=dict)
    @classmethod
    def succeeded(cls,**data): return cls(SkillStatus.SUCCESS,data=data)
    @classmethod
    def running(cls,**data): return cls(SkillStatus.RUNNING,data=data)
    @classmethod
    def failed(cls,code,message,retryable=False,**details): return cls(SkillStatus.FAILURE,FailureReason(code,message,retryable,details))
@dataclass(frozen=True)
class Condition:
    name: str; passed: bool; code: str="PRECONDITION_NOT_MET"; retryable: bool=False; details: dict[str,Any]=field(default_factory=dict)
@dataclass
class SkillContext:
    backend: Backend; logger: EventLogger; config: dict[str,Any]; target_id: str|None=None; basket_id: str|None=None; metrics: dict[str,int]=field(default_factory=dict); last_path: list[Vec2]=field(default_factory=list)
class Skill(ABC):
    name="abstract_skill"; preconditions_spec=(); postconditions_spec=()
    def __init__(self,context: SkillContext,**params): self.context=context; self.params=params; self._started=False
    @abstractmethod
    def _run(self)->SkillResult: raise NotImplementedError
    def preconditions(self)->list[Condition]: return []
    def postconditions(self)->list[Condition]: return []
    def describe(self): return {"name":self.name,"params":self.params,"preconditions":list(self.preconditions_spec),"postconditions":list(self.postconditions_spec)}
    def execute(self):
        state=self.context.backend.snapshot()
        if not self._started:
            self._started=True; self.context.logger.emit("SKILL_STARTED",self.name,state.time,{"skill":self.name,"params":self.params})
        for c in self.preconditions():
            if not c.passed:
                result=SkillResult.failed(c.code,f"{self.name} 前置条件失败: {c.name}",c.retryable,condition=c.name,**c.details); self._log_result(result,state.time); return result
        result=self._run()
        if result.status==SkillStatus.SUCCESS:
            for c in self.postconditions():
                if not c.passed:
                    result=SkillResult.failed(c.code if c.code!="PRECONDITION_NOT_MET" else "POSTCONDITION_NOT_MET",f"{self.name} 后置条件失败: {c.name}",c.retryable,condition=c.name,**c.details); break
        if result.status!=SkillStatus.RUNNING: self._log_result(result,self.context.backend.snapshot().time)
        return result
    def _log_result(self,result,sim_time):
        f=result.failure
        self.context.logger.emit("SKILL_RESULT",f.message if f else f"{self.name} 完成",sim_time,{"skill":self.name,"status":result.status.value,"failure_code":f.code if f else None,"retryable":f.retryable if f else False,"details":f.details if f else {},"data":result.data},"ERROR" if f else "INFO")
