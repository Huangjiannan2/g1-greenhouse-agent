import pytest
from g1_greenhouse_agent.backend.base import BackendUnavailable
from g1_greenhouse_agent.backend.isaac_sim import IsaacSimBackend
from g1_greenhouse_agent.backend.lightweight import LightweightBackend
from g1_greenhouse_agent.events import EventLogger
from g1_greenhouse_agent.model import Detection,Vec2
from g1_greenhouse_agent.planning.planner import CANONICAL_PLAN,OpenAICompatiblePlanner,PlanningError,validate_plan
from g1_greenhouse_agent.policy import VLAPolicy,PolicyUnavailable,apply_auxiliary_ranking
from g1_greenhouse_agent.skills.base import SkillContext,SkillStatus
from g1_greenhouse_agent.skills.scripted import PickTomatoSkill,skill_contracts

def test_every_script_skill_declares_contract():
    contracts=skill_contracts()
    assert len(contracts)==8
    assert all(c["preconditions"] and c["postconditions"] for c in contracts)

def test_precondition_failure_is_structured(base_config):
    backend=LightweightBackend(base_config); context=SkillContext(backend,EventLogger(),base_config)
    result=PickTomatoSkill(context).execute()
    assert result.status==SkillStatus.FAILURE
    assert result.failure.code=="TARGET_NOT_PICKABLE"
    assert result.failure.details["condition"]=="ripe_target_on_plant"

def test_vla_interface_fails_loudly_without_runtime():
    with pytest.raises(PolicyUnavailable) as caught: VLAPolicy().act(None)
    assert caught.value.code=="POLICY_NOT_IMPLEMENTED"

def test_vlm_can_reorder_but_not_rewrite_truth_fields():
    detections=[Detection("a",Vec2(1,1),"unripe",.9,2),Detection("b",Vec2(2,1),"ripe",.8,3)]
    class Ranker:
        def rank(self,ids): return ["b","not_in_scene"]
    ranked=apply_auxiliary_ranking(detections,Ranker())
    assert ranked[0].target_id=="b" and ranked[1].ripeness=="unripe"

def test_llm_plan_schema_and_order_are_enforced():
    with pytest.raises(PlanningError): validate_plan({"steps":[{"skill":"pick_tomato"}]})
    payload={"steps":[{"skill":name,"params":{}} for name in CANONICAL_PLAN]}
    assert len(validate_plan(payload))==8

def test_llm_failure_has_deterministic_fallback(base_config):
    logger=EventLogger(); planner=OpenAICompatiblePlanner(base_config["planner"],logger)
    steps=planner.plan(LightweightBackend(base_config).snapshot())
    assert tuple(s.skill for s in steps)==CANONICAL_PLAN
    assert logger.count("LLM_FALLBACK")==1

def test_isaac_adapter_does_not_fake_availability(base_config):
    base_config["backend"]="isaac_sim"
    with pytest.raises(BackendUnavailable): IsaacSimBackend(base_config)
