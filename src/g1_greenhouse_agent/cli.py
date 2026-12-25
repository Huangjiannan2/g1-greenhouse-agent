from __future__ import annotations
import argparse,json,sys
from .backend.base import BackendUnavailable
from .config import ConfigError,load_config
from .evaluation import run_benchmark
from .recording import RecordingUnavailable
from .replay import replay_run
from .runner import run_mission
from .skills.scripted import skill_contracts
def build_parser():
    p=argparse.ArgumentParser(prog="g1-greenhouse",description="G1 智慧温室任务状态机"); sub=p.add_subparsers(dest="command",required=True)
    run=sub.add_parser("run"); run.add_argument("--config",default="configs/default.yaml"); run.add_argument("--output",default="runs/demo"); run.add_argument("--mode",choices=["rule","react"],default="rule"); run.add_argument("--backend",choices=["lightweight","isaac_sim"]); run.add_argument("--video",action="store_true")
    b=sub.add_parser("benchmark"); b.add_argument("--config",default="configs/default.yaml"); b.add_argument("--output",default="runs/benchmark"); b.add_argument("--runs",type=int); b.add_argument("--seed",type=int); b.add_argument("--modes",nargs="+",choices=["rule","react"])
    r=sub.add_parser("replay"); r.add_argument("--run-dir",required=True); r.add_argument("--output",required=True)
    sub.add_parser("contracts"); return p
def main(argv=None):
    args=build_parser().parse_args(argv)
    try:
        if args.command=="contracts": print(json.dumps(skill_contracts(),ensure_ascii=False,indent=2)); return 0
        if args.command=="run":
            config=load_config(args.config)
            if args.backend: config["backend"]=args.backend
            result=run_mission(config,args.output,args.mode,args.video); print(json.dumps(result.summary(),ensure_ascii=False,indent=2)); return 0 if result.success else 2
        if args.command=="benchmark":
            report=run_benchmark(load_config(args.config),args.output,args.runs,args.modes,args.seed); print(json.dumps(report["by_mode"],ensure_ascii=False,indent=2)); return 0
        if args.command=="replay":
            report=replay_run(args.run_dir,args.output); print(json.dumps(report,ensure_ascii=False,indent=2)); return 0 if report["matched"] else 3
    except (ConfigError,BackendUnavailable,RecordingUnavailable,FileNotFoundError,ValueError) as exc: print(f"错误: {exc}",file=sys.stderr); return 4
    return 1
if __name__=="__main__": raise SystemExit(main())
