from __future__ import annotations
import csv,json
from collections import Counter
from pathlib import Path
from statistics import mean
from .runner import run_mission
from .scenario import randomize_config
def _aggregate(records):
    return {"runs":len(records),"successes":sum(r["success"] for r in records),"success_rate":round(sum(r["success"] for r in records)/max(1,len(records)),4),"average_steps":round(mean(r["steps"] for r in records),2) if records else 0,"average_sim_time":round(mean(r["sim_time"] for r in records),2) if records else 0,"average_replans":round(mean(r["replans"] for r in records),2) if records else 0,"average_planning_calls":round(mean(r["planning_calls"] for r in records),2) if records else 0,"failures":dict(Counter(r["failure_code"] for r in records if not r["success"]))}
def run_benchmark(base_config,output_dir,runs=None,modes=None,base_seed=None):
    output=Path(output_dir).resolve(); output.mkdir(parents=True,exist_ok=True); ev=base_config.get("evaluation",{}); count=int(runs if runs is not None else ev.get("runs",12)); selected=modes or list(ev.get("modes",["rule","react"])); seed0=int(base_seed if base_seed is not None else ev.get("base_seed",1000)); records=[]
    for mode in selected:
        for index in range(count):
            seed=seed0+index; config=randomize_config(base_config,seed); config["backend"]="lightweight"; result=run_mission(config,output/mode/f"seed_{seed}",mode)
            records.append({"mode":mode,"seed":seed,"success":result.success,"failure_code":result.failure_code,"steps":result.steps,"sim_time":result.sim_time,"replans":result.metrics.get("replans",0),"planning_calls":result.metrics.get("planning_calls",0),"run_dir":result.run_dir})
    report={"schema_version":1,"base_seed":seed0,"runs_per_mode":count,"paired_seeds":True,"by_mode":{m:_aggregate([r for r in records if r["mode"]==m]) for m in selected},"comparison_note":"ReAct 与规则规划器共用技能和后端；指标为描述性结果，不代表统计显著性。","records":records}
    with (output/"benchmark.json").open("w",encoding="utf-8") as h: json.dump(report,h,ensure_ascii=False,indent=2)
    with (output/"benchmark.csv").open("w",encoding="utf-8-sig",newline="") as h:
        writer=csv.DictWriter(h,fieldnames=list(records[0]) if records else ["mode"]); writer.writeheader(); writer.writerows(records)
    return report
