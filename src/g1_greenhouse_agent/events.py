from __future__ import annotations
import json, time
from dataclasses import asdict, dataclass, field, is_dataclass
from pathlib import Path
from typing import Any

@dataclass(frozen=True)
class Event:
    sequence: int
    sim_time: float
    type: str
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    level: str = "INFO"
    wall_time: float = field(default_factory=time.time)

def _jsonable(value: Any) -> Any:
    if is_dataclass(value): return _jsonable(asdict(value))
    if isinstance(value,dict): return {str(k):_jsonable(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [_jsonable(v) for v in value]
    if hasattr(value,"as_list"): return value.as_list()
    if isinstance(value,(str,int,float,bool)) or value is None: return value
    return str(value)

class EventLogger:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.events: list[Event] = []
        self._sequence = 0
        self._handle = None
        if self.path:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            self._handle = self.path.open("w",encoding="utf-8")
    def emit(self,event_type: str,message: str,sim_time: float=0.0,data: dict[str,Any] | None=None,level: str="INFO") -> Event:
        self._sequence += 1
        event = Event(self._sequence,round(sim_time,6),event_type,message,_jsonable(data or {}),level)
        self.events.append(event)
        if self._handle:
            self._handle.write(json.dumps(_jsonable(event),ensure_ascii=False)+"\n")
            self._handle.flush()
        return event
    def count(self,event_type: str) -> int: return sum(e.type==event_type for e in self.events)
    def close(self) -> None:
        if self._handle: self._handle.close(); self._handle=None
    def __enter__(self): return self
    def __exit__(self,*_): self.close()

def read_events(path: str | Path) -> list[dict[str,Any]]:
    with Path(path).open("r",encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]
