from __future__ import annotations
import copy
from pathlib import Path
from typing import Any
import yaml

class ConfigError(ValueError): pass

def _deep_merge(base: dict[str,Any], overlay: dict[str,Any]) -> dict[str,Any]:
    result=copy.deepcopy(base)
    for key,value in overlay.items():
        result[key]=_deep_merge(result[key],value) if isinstance(value,dict) and isinstance(result.get(key),dict) else copy.deepcopy(value)
    return result

def load_config(path: str | Path) -> dict[str,Any]:
    config_path=Path(path).resolve()
    with config_path.open("r",encoding="utf-8") as handle: raw=yaml.safe_load(handle) or {}
    if not isinstance(raw,dict): raise ConfigError("YAML 根节点必须是映射")
    extends=raw.pop("extends",None)
    if extends: raw=_deep_merge(load_config(config_path.parent/extends),raw)
    raw.setdefault("project_root",str(config_path.parent.parent))
    validate_config(raw)
    return raw

def validate_config(config: dict[str,Any]) -> None:
    required=("backend","simulation","robot","grid","world","mission")
    missing=[k for k in required if k not in config]
    if missing: raise ConfigError(f"缺少配置段: {', '.join(missing)}")
    if config["backend"] not in {"lightweight","isaac_sim"}: raise ConfigError("backend 仅支持 lightweight 或 isaac_sim")
    if config["simulation"]["dt"]<=0 or config["simulation"]["max_steps"]<=0 or config["grid"]["resolution"]<=0: raise ConfigError("dt/max_steps/resolution 必须为正数")
    world=config["world"]
    if len(world.get("bounds",[]))!=4: raise ConfigError("world.bounds 必须为 [xmin,ymin,xmax,ymax]")
    if not world.get("tomatoes") or not world.get("baskets"): raise ConfigError("至少需要一个番茄和一个收集筐")
    ids=[item["id"] for item in world["tomatoes"]]
    if len(ids)!=len(set(ids)): raise ConfigError("番茄 id 必须唯一")
    for tomato in world["tomatoes"]:
        if tomato.get("ripeness") not in {"ripe","unripe"}: raise ConfigError("ripeness 必须为 ripe/unripe")

def save_config_snapshot(config: dict[str,Any],path: str | Path) -> None:
    snapshot=copy.deepcopy(config); snapshot.pop("project_root",None)
    with Path(path).open("w",encoding="utf-8",newline="\n") as handle: yaml.safe_dump(snapshot,handle,allow_unicode=True,sort_keys=False)
