from __future__ import annotations
import copy
from pathlib import Path
import pytest
from g1_greenhouse_agent.agent import MissionAgent
from g1_greenhouse_agent.backend.lightweight import LightweightBackend
from g1_greenhouse_agent.config import load_config
from g1_greenhouse_agent.events import EventLogger
ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture
def base_config():
    return copy.deepcopy(load_config(ROOT/"configs/default.yaml"))
def execute(config,mode="rule"):
    logger=EventLogger(); backend=LightweightBackend(config); result=MissionAgent(backend,config,logger,mode).run(); return result,logger
