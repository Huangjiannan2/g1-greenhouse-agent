from __future__ import annotations
import json
from pathlib import Path
from .agent import MissionAgent
from .backend.factory import create_backend
from .config import save_config_snapshot
from .events import EventLogger
from .recording import DualViewRecorder
def _write_json(path,payload):
    with Path(path).open("w",encoding="utf-8",newline="\n") as h: json.dump(payload,h,ensure_ascii=False,indent=2); h.write("\n")
def run_mission(config,run_dir,mode="rule",video=False,backend=None):
    output=Path(run_dir).resolve(); output.mkdir(parents=True,exist_ok=True); save_config_snapshot(config,output/"resolved_config.yaml")
    _write_json(output/"run_manifest.json",{"schema_version":1,"project":"g1-greenhouse-agent","seed":config.get("seed"),"mode":mode,"backend":config["backend"],"config_snapshot":"resolved_config.yaml","events":"events.jsonl","summary":"summary.json","deterministic_replay":config["backend"]=="lightweight","verification_scope":"lightweight_logic" if config["backend"]=="lightweight" else "isaac_adapter_runtime"})
    logger=EventLogger(output/"events.jsonl"); owned=backend is None; active=backend or create_backend(config); recorder=None; result=None
    try:
        recording=config.get("recording",{})
        if video or recording.get("enabled",False): recorder=DualViewRecorder(output/"dual_view.mp4",recording)
        agent=MissionAgent(active,config,logger,mode)
        if recorder: recorder.capture(active.snapshot(),agent.context.last_path)
        agent.start()
        while not agent.done:
            agent.step()
            if recorder: recorder.capture(active.snapshot(),agent.context.last_path)
        result=agent.run(); result.run_dir=str(output)
        if recorder: recorder.close(); result.metrics["video"]=recorder.metadata(); recorder=None
        _write_json(output/"summary.json",result.summary()); return result
    finally:
        if recorder: recorder.close()
        logger.close()
        if owned: active.close()
