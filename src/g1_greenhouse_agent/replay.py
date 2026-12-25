from __future__ import annotations
import json
from pathlib import Path
from .config import load_config
from .events import read_events
from .runner import run_mission
def _read(path):
    with Path(path).open("r",encoding="utf-8") as h: return json.load(h)
def replay_run(run_dir,output_dir):
    source=Path(run_dir).resolve(); manifest=_read(source/"run_manifest.json"); original=_read(source/"summary.json")
    if manifest["backend"]!="lightweight": raise ValueError("自动确定性回放仅支持 lightweight")
    replayed=run_mission(load_config(source/manifest["config_snapshot"]),output_dir,manifest["mode"]); signature=replayed.signature(); original_signature={k:original.get(k) for k in signature}; matched=original_signature==signature
    failures=[e["data"].get("failure_code") for e in read_events(source/"events.jsonl") if e["type"]=="SKILL_RESULT" and e["data"].get("status")=="FAILURE"]
    report={"matched":matched,"source_run":str(source),"replay_run":replayed.run_dir,"original_failure_code":original.get("failure_code"),"replayed_failure_code":replayed.failure_code,"original_skill_failures":failures,"original_signature":original_signature,"replay_signature":signature,"comparison":"成功状态、失败码、步数、目标、机器人位置、番茄/筐状态和重规划次数逐项比较"}
    with (Path(output_dir).resolve()/"replay_report.json").open("w",encoding="utf-8") as h: json.dump(report,h,ensure_ascii=False,indent=2)
    return report
