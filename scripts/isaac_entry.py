from __future__ import annotations
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from g1_greenhouse_agent.config import load_config

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--config",default=str(ROOT/"configs/isaac_sim.yaml")); parser.add_argument("--output",default=str(ROOT/"runs/isaac_demo")); parser.add_argument("--mode",choices=["rule","react"],default="rule"); args=parser.parse_args()
    config=load_config(args.config)
    try:
        from isaacsim import SimulationApp
    except ImportError as exc:
        print("必须在 Isaac Sim 4.5 自带 Python 中运行",file=sys.stderr); raise SystemExit(4) from exc
    app=SimulationApp({"headless":bool(config.get("isaac",{}).get("headless",False))})
    try:
        from g1_greenhouse_agent.backend.isaac_sim import IsaacSimBackend
        from g1_greenhouse_agent.runner import run_mission
        backend=IsaacSimBackend(config,simulation_app=app)
        result=run_mission(config,args.output,args.mode,backend=backend)
        print(json.dumps(result.summary(),ensure_ascii=False,indent=2)); return 0 if result.success else 2
    finally: app.close()
if __name__=="__main__": raise SystemExit(main())
