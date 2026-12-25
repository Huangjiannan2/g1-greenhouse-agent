from conftest import execute

def test_occluded_targets_fail_structurally(base_config):
    base_config["world"]["obstacles"].append({"id":"opaque_leaf_wall","position":[4.1,2.55],"half_extents":[0.65,0.55],"blocks_motion":True,"occludes":True})
    result,logger=execute(base_config)
    assert not result.success and result.failure_code=="TARGET_OCCLUDED"
    assert logger.count("SCAN_OBSERVATION")>=1
    assert all(t.status=="plant" for t in result.final_state.tomatoes.values())

def test_one_grasp_failure_retries_then_succeeds(base_config):
    base_config["failure_injection"]["grasp_failures"]=1
    result,logger=execute(base_config)
    assert result.success
    assert logger.count("GRASP_ATTEMPT")==2
    assert logger.count("SKILL_RETRY")==1

def test_persistent_grasp_failure_is_reported(base_config):
    base_config["failure_injection"]["grasp_failures"]=5
    result,_=execute(base_config)
    assert not result.success and result.failure_code=="GRASP_FAILED"
    assert result.final_state.robot.holding is None

def test_occupied_basket_does_not_claim_placement(base_config):
    base_config["world"]["baskets"][0]["initial_contents"]=["existing"]
    result,_=execute(base_config)
    assert not result.success and result.failure_code=="BASKET_OCCUPIED"
    assert result.final_state.baskets["basket_01"].contents==["existing"]
    assert result.final_state.robot.holding==result.target_id

def test_geometric_verification_rejects_bad_release(base_config):
    base_config["failure_injection"]["placement_offset"]=[0.9,0.0]
    result,logger=execute(base_config)
    assert not result.success and result.failure_code=="PLACEMENT_NOT_VERIFIED"
    assert result.final_state.baskets["basket_01"].contents==[]
    assert logger.count("PLACEMENT_VERIFICATION")==1

def test_place_failure_can_retry_without_duplicating_fruit(base_config):
    base_config["failure_injection"]["place_failures"]=1
    result,logger=execute(base_config)
    assert result.success
    assert logger.count("PLACE_ATTEMPT")==2
    assert result.final_state.baskets["basket_01"].contents==[result.target_id]
