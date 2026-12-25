from conftest import execute
from g1_greenhouse_agent.backend.lightweight import LightweightBackend
from g1_greenhouse_agent.model import Vec2

def test_nominal_complete_task_cycle(base_config):
    result,logger=execute(base_config)
    assert result.success,result.failure_message
    target=result.final_state.tomatoes[result.target_id]
    basket=result.final_state.baskets[result.basket_id]
    assert target.is_ripe and target.status=="in_basket"
    assert target.id in basket.contents and basket.contains(target.position)
    assert result.final_state.robot.holding is None
    assert result.final_state.robot.charging
    assert result.final_state.robot.position.distance_to(result.final_state.charger)<=base_config["simulation"]["dock_tolerance"]
    assert logger.count("PLACEMENT_VERIFICATION")==1

def test_react_baseline_uses_same_verified_skills(base_config):
    result,logger=execute(base_config,"react")
    assert result.success
    assert result.metrics["planning_calls"]==8
    assert logger.count("REACT_STEP")==8

def test_unripe_fruit_is_never_selected(base_config):
    for tomato in base_config["world"]["tomatoes"]: tomato["ripeness"]="unripe"
    result,_=execute(base_config)
    assert not result.success and result.failure_code=="NO_RIPE_TARGET"
    assert all(t.status=="plant" for t in result.final_state.tomatoes.values())

def test_lightweight_snapshot_is_isolated(base_config):
    backend=LightweightBackend(base_config)
    baseline=backend.snapshot()
    snapshot=backend.snapshot()
    assert snapshot==baseline
    assert snapshot is not baseline
    assert snapshot.robot is not baseline.robot
    assert snapshot.tomatoes["tomato_ripe_01"] is not baseline.tomatoes["tomato_ripe_01"]
    assert snapshot.baskets["basket_01"] is not baseline.baskets["basket_01"]
    assert snapshot.baskets["basket_01"].contents is not baseline.baskets["basket_01"].contents
    assert snapshot.obstacles["crop_bed_north"] is not baseline.obstacles["crop_bed_north"]

    snapshot.robot.heading=1.2
    snapshot.tomatoes["tomato_ripe_01"].status="held"
    snapshot.baskets["basket_01"].contents.append("external")
    snapshot.obstacles["crop_bed_north"].position=Vec2(0,0)

    assert baseline.robot.heading==0
    assert baseline.tomatoes["tomato_ripe_01"].status=="plant"
    assert baseline.baskets["basket_01"].contents==[]
    assert baseline.obstacles["crop_bed_north"].position==Vec2(5.1,4.8)
    assert backend.snapshot()==baseline
