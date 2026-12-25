from __future__ import annotations
from dataclasses import dataclass,field
from typing import Any,Protocol
from ..model import WorldState
@dataclass(frozen=True)
class PolicyObservation:
    world: WorldState; rgb: bytes|None=None; depth: bytes|None=None; proprioception: dict[str,float]=field(default_factory=dict)
@dataclass(frozen=True)
class PolicyAction:
    kind: str; name: str; values: tuple[float,...]=(); parameters: dict[str,Any]=field(default_factory=dict)
class PolicyUnavailable(RuntimeError):
    def __init__(self,policy_type,message): super().__init__(message); self.code="POLICY_NOT_IMPLEMENTED"; self.policy_type=policy_type
class LowLevelPolicy(Protocol):
    def reset(self,observation: PolicyObservation)->None: ...
    def act(self,observation: PolicyObservation)->PolicyAction: ...
class ScriptedPolicy:
    def __init__(self,skill_name): self.skill_name=skill_name
    def reset(self,observation): pass
    def act(self,observation): return PolicyAction("scripted_skill",self.skill_name)
class ExternalLearnedPolicy:
    policy_type="external"
    def __init__(self,checkpoint="",runtime=None): self.checkpoint=checkpoint; self.runtime=runtime
    def reset(self,observation):
        if self.runtime is None: raise PolicyUnavailable(self.policy_type,f"{self.policy_type} 仅提供接口；不会自动改用脚本策略")
        self.runtime.reset(observation)
    def act(self,observation):
        if self.runtime is None: raise PolicyUnavailable(self.policy_type,f"{self.policy_type} runtime 未配置")
        action=self.runtime.act(observation)
        if not isinstance(action,PolicyAction): raise TypeError("Learned policy 必须返回 PolicyAction")
        return action
class VLAPolicy(ExternalLearnedPolicy): policy_type="vla"
class DiffusionPolicy(ExternalLearnedPolicy): policy_type="diffusion"
def create_policy(config,skill_name):
    kind=config.get("type","scripted")
    if kind=="scripted": return ScriptedPolicy(skill_name)
    if kind=="vla": return VLAPolicy(config.get("checkpoint",""))
    if kind=="diffusion": return DiffusionPolicy(config.get("checkpoint",""))
    raise ValueError(f"未知 policy.type: {kind}")
