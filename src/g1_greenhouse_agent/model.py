from __future__ import annotations
from dataclasses import dataclass, field, replace
from typing import Any, Iterable

@dataclass(frozen=True)
class Vec2:
    x: float = 0.0
    y: float = 0.0
    @classmethod
    def from_value(cls, value: "Vec2 | Iterable[float]") -> "Vec2":
        if isinstance(value, Vec2): return value
        x, y = value
        return cls(float(x), float(y))
    def __add__(self, other: "Vec2") -> "Vec2": return Vec2(self.x + other.x, self.y + other.y)
    def __sub__(self, other: "Vec2") -> "Vec2": return Vec2(self.x - other.x, self.y - other.y)
    def __mul__(self, scalar: float) -> "Vec2": return Vec2(self.x * scalar, self.y * scalar)
    def length(self) -> float: return (self.x * self.x + self.y * self.y) ** 0.5
    def distance_to(self, other: "Vec2") -> float: return (self - other).length()
    def normalized(self) -> "Vec2":
        length = self.length()
        return Vec2() if length < 1e-12 else self * (1.0 / length)
    def as_list(self) -> list[float]: return [round(self.x, 6), round(self.y, 6)]

@dataclass
class Tomato:
    id: str
    position: Vec2
    approach: Vec2
    ripeness: str = "unripe"
    radius: float = 0.09
    status: str = "plant"
    @property
    def is_ripe(self) -> bool: return self.ripeness == "ripe"

@dataclass
class Basket:
    id: str
    position: Vec2
    approach: Vec2
    half_extents: Vec2 = field(default_factory=lambda: Vec2(0.35, 0.35))
    capacity: int = 1
    contents: list[str] = field(default_factory=list)
    def contains(self, position: Vec2) -> bool:
        return abs(position.x-self.position.x) <= self.half_extents.x and abs(position.y-self.position.y) <= self.half_extents.y
    @property
    def occupied(self) -> bool: return len(self.contents) >= self.capacity

@dataclass
class Obstacle:
    id: str
    position: Vec2
    half_extents: Vec2
    dynamic: bool = False
    velocity: Vec2 = field(default_factory=Vec2)
    blocks_motion: bool = True
    occludes: bool = True

@dataclass
class RobotState:
    position: Vec2
    heading: float = 0.0
    holding: str | None = None
    charging: bool = True
    radius: float = 0.18

@dataclass
class WorldState:
    bounds: tuple[float, float, float, float]
    robot: RobotState
    charger: Vec2
    row_entry: Vec2
    tomatoes: dict[str, Tomato]
    baskets: dict[str, Basket]
    obstacles: dict[str, Obstacle]
    time: float = 0.0
    tick: int = 0

    def clone(self) -> "WorldState":
        """Copy mutable state while safely sharing frozen vectors and immutable values."""
        return WorldState(
            bounds=self.bounds,
            robot=replace(self.robot),
            charger=self.charger,
            row_entry=self.row_entry,
            tomatoes={key: replace(tomato) for key, tomato in self.tomatoes.items()},
            baskets={
                key: replace(basket, contents=list(basket.contents))
                for key, basket in self.baskets.items()
            },
            obstacles={key: replace(obstacle) for key, obstacle in self.obstacles.items()},
            time=self.time,
            tick=self.tick,
        )

@dataclass(frozen=True)
class Detection:
    target_id: str
    position: Vec2
    ripeness: str
    confidence: float
    distance: float

@dataclass(frozen=True)
class ScanObservation:
    detections: tuple[Detection, ...]
    occluded_count: int = 0
    out_of_range_count: int = 0

@dataclass(frozen=True)
class OperationResult:
    ok: bool
    code: str = "OK"
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)

@dataclass
class MissionResult:
    success: bool
    state: str
    failure_code: str | None
    failure_message: str | None
    steps: int
    sim_time: float
    target_id: str | None
    basket_id: str | None
    metrics: dict[str, Any]
    final_state: WorldState
    run_dir: str | None = None
    def signature(self) -> dict[str, Any]:
        return {
            "success": self.success, "state": self.state, "failure_code": self.failure_code,
            "steps": self.steps, "target_id": self.target_id, "basket_id": self.basket_id,
            "robot_position": self.final_state.robot.position.as_list(),
            "holding": self.final_state.robot.holding, "charging": self.final_state.robot.charging,
            "tomatoes": {k: {"status": t.status, "position": t.position.as_list()} for k,t in sorted(self.final_state.tomatoes.items())},
            "baskets": {k: sorted(b.contents) for k,b in sorted(self.final_state.baskets.items())},
            "replans": self.metrics.get("replans", 0),
        }
    def summary(self) -> dict[str, Any]:
        return {**self.signature(), "failure_message": self.failure_message, "sim_time": round(self.sim_time,3), "metrics": self.metrics, "run_dir": self.run_dir}
