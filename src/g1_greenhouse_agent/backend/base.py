from __future__ import annotations
from abc import ABC,abstractmethod
from typing import Any
from ..model import ScanObservation,Vec2,WorldState
class BackendUnavailable(RuntimeError): pass
class Backend(ABC):
    @abstractmethod
    def snapshot(self)->WorldState: raise NotImplementedError
    @abstractmethod
    def scan(self)->ScanObservation: raise NotImplementedError
    @abstractmethod
    def move_step(self,waypoint: Vec2): raise NotImplementedError
    @abstractmethod
    def wait(self)->None: raise NotImplementedError
    @abstractmethod
    def grasp(self,target_id: str): raise NotImplementedError
    @abstractmethod
    def place(self,basket_id: str): raise NotImplementedError
    @abstractmethod
    def verify_placement(self,target_id: str,basket_id: str): raise NotImplementedError
    @abstractmethod
    def dock(self): raise NotImplementedError
    @abstractmethod
    def line_of_sight(self,start: Vec2,end: Vec2)->bool: raise NotImplementedError
    def metadata(self)->dict[str,Any]: return {"backend":self.__class__.__name__}
    def close(self)->None: pass
