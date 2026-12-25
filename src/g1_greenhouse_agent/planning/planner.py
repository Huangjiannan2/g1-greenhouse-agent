from __future__ import annotations
import json,os,urllib.error,urllib.request
from dataclasses import dataclass,field
from typing import Any
from ..events import EventLogger
from ..model import WorldState
CANONICAL_PLAN=("navigate_to_row","scan_tomato","approach_tomato","pick_tomato","transport_to_basket","place_tomato","verify_placement","return_to_charger")
@dataclass(frozen=True)
class PlanStep:
    skill: str
    params: dict[str,Any]=field(default_factory=dict)
class PlanningError(RuntimeError):
    def __init__(self,code,message): super().__init__(message); self.code=code
class Planner:
    reactive=False
    def plan(self,state: WorldState): raise NotImplementedError
    def next_step(self,state,successful_skills): raise NotImplementedError
class RuleBasedPlanner(Planner):
    def plan(self,state): return [PlanStep(name) for name in CANONICAL_PLAN]
class ReActPlanner(Planner):
    reactive=True
    def __init__(self,logger: EventLogger): self.logger=logger; self.planning_calls=0
    def plan(self,state): return []
    def next_step(self,state,successful_skills):
        self.planning_calls+=1; index=len(successful_skills)
        if index>=len(CANONICAL_PLAN): return None
        name=CANONICAL_PLAN[index]
        rationale={"navigate_to_row":"先在扫描位获取观测","scan_tomato":"只选择可见成熟候选","approach_tomato":"接近已选目标","pick_tomato":"满足可达和无遮挡后采摘","transport_to_basket":"搬运至收集筐","place_tomato":"释放目标但不预放入筐成功","verify_placement":"独立检查几何位置和夹爪","return_to_charger":"验证后返回充电区"}[name]
        self.logger.emit("REACT_STEP",rationale,state.time,{"action":name,"observation":{"robot":state.robot.position.as_list(),"holding":state.robot.holding,"charging":state.robot.charging},"successful_skills":list(successful_skills),"planning_call":self.planning_calls})
        return PlanStep(name)
def validate_plan(payload):
    if not isinstance(payload,dict) or not isinstance(payload.get("steps"),list): raise PlanningError("INVALID_PLAN_SCHEMA","LLM 输出必须包含 steps 数组")
    steps=[]
    for item in payload["steps"]:
        if not isinstance(item,dict) or not isinstance(item.get("skill"),str) or not isinstance(item.get("params",{}),dict): raise PlanningError("INVALID_PLAN_SCHEMA","step/params schema 无效")
        steps.append(PlanStep(item["skill"],item.get("params",{})))
    if tuple(s.skill for s in steps)!=CANONICAL_PLAN: raise PlanningError("INVALID_PLAN_ORDER","技能顺序不符合任务状态机约束")
    return steps
class OpenAICompatiblePlanner(Planner):
    def __init__(self,config,logger): self.config=config; self.logger=logger; self.fallback=RuleBasedPlanner(); self.allow_fallback=bool(config.get("allow_fallback",True))
    def plan(self,state):
        try:
            steps=self._request_plan(state); self.logger.emit("LLM_PLAN_ACCEPTED","LLM 计划通过校验",state.time,{"steps":[s.skill for s in steps]}); return steps
        except (PlanningError,urllib.error.URLError,TimeoutError,KeyError,ValueError) as exc:
            code=exc.code if isinstance(exc,PlanningError) else "LLM_REQUEST_FAILED"
            self.logger.emit("LLM_PLAN_FAILED",str(exc),state.time,{"code":code},"WARNING")
            if not self.allow_fallback: raise PlanningError(code,str(exc)) from exc
            self.logger.emit("LLM_FALLBACK","启用确定性规则规划器",state.time); return self.fallback.plan(state)
    def _request_plan(self,state):
        llm=self.config["llm"]
        if not llm.get("endpoint") or not llm.get("model"): raise PlanningError("LLM_NOT_CONFIGURED","未配置 LLM endpoint/model")
        prompt={"task":"巡检、采摘成熟番茄、入筐验证、返回充电区","allowed_skills":list(CANONICAL_PLAN),"observation":{"robot":state.robot.position.as_list(),"holding":state.robot.holding},"output":{"steps":[{"skill":n,"params":{}} for n in CANONICAL_PLAN]}}
        body=json.dumps({"model":llm["model"],"temperature":float(llm.get("temperature",0)),"response_format":{"type":"json_object"},"messages":[{"role":"system","content":"只输出符合 schema 的 JSON，不输出思维过程。"},{"role":"user","content":json.dumps(prompt,ensure_ascii=False)}]}).encode()
        headers={"Content-Type":"application/json"}; key=os.environ.get(llm.get("api_key_env","G1_LLM_API_KEY"),"")
        if key: headers["Authorization"]=f"Bearer {key}"
        request=urllib.request.Request(llm["endpoint"],data=body,headers=headers)
        with urllib.request.urlopen(request,timeout=float(llm.get("timeout_seconds",20))) as response: payload=json.loads(response.read().decode())
        content=payload["choices"][0]["message"]["content"].strip()
        if content.startswith("```"): content=content.strip("`").removeprefix("json").strip()
        return validate_plan(json.loads(content))
def build_planner(config,mode,logger):
    if mode=="react": return ReActPlanner(logger)
    kind=config.get("planner",{}).get("type","rule")
    if kind=="rule": return RuleBasedPlanner()
    if kind=="openai_compatible": return OpenAICompatiblePlanner(config["planner"],logger)
    raise PlanningError("UNKNOWN_PLANNER",f"未知 planner.type: {kind}")
