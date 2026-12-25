from __future__ import annotations
import copy, random
from typing import Any
from .model import Basket,Obstacle,RobotState,Tomato,Vec2,WorldState

def _vec(value: Any) -> Vec2: return Vec2.from_value(value)

def build_world(config: dict[str,Any]) -> WorldState:
    world,robot=config["world"],config["robot"]
    tomatoes={i["id"]:Tomato(i["id"],_vec(i["position"]),_vec(i["approach"]),i["ripeness"],float(i.get("radius",.09))) for i in world["tomatoes"]}
    baskets={i["id"]:Basket(i["id"],_vec(i["position"]),_vec(i["approach"]),_vec(i.get("half_extents",[.35,.35])),int(i.get("capacity",1)),list(i.get("initial_contents",[]))) for i in world["baskets"]}
    obstacles={}
    for dynamic,key in ((False,"obstacles"),(True,"dynamic_obstacles")):
        for i in world.get(key,[]):
            o=Obstacle(i["id"],_vec(i["position"]),_vec(i["half_extents"]),dynamic,_vec(i.get("velocity",[0,0])),bool(i.get("blocks_motion",True)),bool(i.get("occludes",True)))
            obstacles[o.id]=o
    return WorldState(tuple(float(v) for v in world["bounds"]),RobotState(_vec(robot["position"]),float(robot.get("heading",0)),radius=float(robot.get("radius",.18))),_vec(world["charger"]),_vec(world["row_entry"]),tomatoes,baskets,obstacles)

def randomize_config(config: dict[str,Any],seed: int) -> dict[str,Any]:
    rng=random.Random(seed); result=copy.deepcopy(config); result["seed"]=seed
    ev=result.get("evaluation",{}); injection=result.setdefault("failure_injection",{})
    injection["grasp_failures"]=1 if rng.random()<ev.get("grasp_failure_probability",0) else 0
    occupied=rng.random()<ev.get("occupied_basket_probability",0)
    result["world"]["baskets"][0]["initial_contents"]=["preexisting_tomato"] if occupied else []
    if rng.random()<ev.get("dynamic_obstacle_probability",0):
        result["world"]["dynamic_obstacles"]=[{"id":"moving_worker","position":[rng.uniform(3.7,5),rng.uniform(4,4.5)],"half_extents":[.28,.28],"velocity":[0,rng.uniform(-.65,-.4)],"occludes":True}]
    else: result["world"]["dynamic_obstacles"]=[]
    ripe=result["world"]["tomatoes"][0]; delta=rng.uniform(-.15,.15)
    ripe["position"][0]+=delta; ripe["approach"][0]+=delta
    return result
