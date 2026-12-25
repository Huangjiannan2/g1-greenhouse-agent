from __future__ import annotations
import math
from .model import Obstacle, Vec2

def point_in_expanded_obstacle(point: Vec2, obstacle: Obstacle, padding: float = 0.0) -> bool:
    return abs(point.x-obstacle.position.x) <= obstacle.half_extents.x+padding and abs(point.y-obstacle.position.y) <= obstacle.half_extents.y+padding

def segment_intersects_obstacle(start: Vec2, end: Vec2, obstacle: Obstacle, padding: float = 0.0) -> bool:
    xmin = obstacle.position.x-obstacle.half_extents.x-padding
    xmax = obstacle.position.x+obstacle.half_extents.x+padding
    ymin = obstacle.position.y-obstacle.half_extents.y-padding
    ymax = obstacle.position.y+obstacle.half_extents.y+padding
    dx, dy = end.x-start.x, end.y-start.y
    t0, t1 = 0.0, 1.0
    for p,q in ((-dx,start.x-xmin),(dx,xmax-start.x),(-dy,start.y-ymin),(dy,ymax-start.y)):
        if abs(p) < 1e-12:
            if q < 0: return False
            continue
        ratio = q/p
        if p < 0:
            if ratio > t1: return False
            t0 = max(t0,ratio)
        else:
            if ratio < t0: return False
            t1 = min(t1,ratio)
    return t0 <= t1

def has_line_of_sight(start: Vec2, end: Vec2, obstacles: list[Obstacle], ignore_ids: set[str] | None = None) -> bool:
    ignored = ignore_ids or set()
    return not any(o.occludes and o.id not in ignored and segment_intersects_obstacle(start,end,o,-0.01) for o in obstacles)

def angle_to(start: Vec2, end: Vec2) -> float: return math.atan2(end.y-start.y,end.x-start.x)
