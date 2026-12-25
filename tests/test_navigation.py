from conftest import execute
from g1_greenhouse_agent.astar import GridMap,astar
from g1_greenhouse_agent.model import Obstacle,Vec2

def test_astar_avoids_expanded_obstacle():
    grid=GridMap((0,0,6,6),.25); obstacle=Obstacle("wall",Vec2(3,3),Vec2(.3,1.5))
    result=astar(grid,Vec2(1,3),Vec2(5,3),[obstacle],.18)
    assert result.ok and len(result.path)>2
    assert all(abs(p.x-3)>.48 or abs(p.y-3)>1.68 for p in result.path)

def test_astar_reports_no_path_for_closed_wall():
    grid=GridMap((0,0,6,6),.25); wall=Obstacle("closed",Vec2(3,3),Vec2(.2,3.2))
    result=astar(grid,Vec2(1,3),Vec2(5,3),[wall],.18)
    assert not result.ok and result.code=="NO_PATH"

def test_dynamic_obstacle_triggers_replanning(base_config):
    base_config["world"]["dynamic_obstacles"]=[{"id":"crossing_worker","position":[3.6,3.8],"half_extents":[.28,.28],"velocity":[0,-.35],"occludes":True}]
    result,logger=execute(base_config)
    assert result.success,result.failure_message
    assert result.metrics["replans"]>=1
    assert logger.count("REPLAN")>=1
