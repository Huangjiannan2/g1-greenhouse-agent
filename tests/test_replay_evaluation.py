import json
from g1_greenhouse_agent.evaluation import run_benchmark
from g1_greenhouse_agent.events import read_events
from g1_greenhouse_agent.replay import replay_run
from g1_greenhouse_agent.runner import run_mission

def test_event_log_and_failure_replay(base_config,tmp_path):
    base_config["failure_injection"]["grasp_failures"]=5
    original=run_mission(base_config,tmp_path/"failed")
    assert not original.success
    events=read_events(tmp_path/"failed/events.jsonl")
    assert events[0]["type"]=="MISSION_STARTED" and events[-1]["type"]=="MISSION_FINISHED"
    report=replay_run(tmp_path/"failed",tmp_path/"replayed")
    assert report["matched"]
    assert report["original_failure_code"]==report["replayed_failure_code"]=="GRASP_FAILED"

def test_success_replay_matches_full_signature(base_config,tmp_path):
    assert run_mission(base_config,tmp_path/"success").success
    assert replay_run(tmp_path/"success",tmp_path/"copy")["matched"]

def test_paired_random_benchmark_writes_json_and_csv(base_config,tmp_path):
    report=run_benchmark(base_config,tmp_path/"bench",runs=2,modes=["rule","react"],base_seed=42)
    assert len(report["records"])==4 and report["paired_seeds"]
    assert set(report["by_mode"])=={"rule","react"}
    assert (tmp_path/"bench/benchmark.json").is_file()
    assert (tmp_path/"bench/benchmark.csv").stat().st_size>100
