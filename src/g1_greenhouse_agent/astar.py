from __future__ import annotations
import heapq,math
from dataclasses import dataclass,field
from .geometry import point_in_expanded_obstacle,segment_intersects_obstacle
from .model import Obstacle,Vec2,WorldState

@dataclass
class PathResult:
    path: list[Vec2]=field(default_factory=list)
    code: str="OK"
    expanded: int=0
    @property
    def ok(self): return self.code=="OK"

class GridMap:
    def __init__(self,bounds,resolution):
        self.xmin,self.ymin,self.xmax,self.ymax=bounds; self.resolution=resolution
        self.width=max(1,math.ceil((self.xmax-self.xmin)/resolution)); self.height=max(1,math.ceil((self.ymax-self.ymin)/resolution))
    def world_to_cell(self,p): return int((p.x-self.xmin)/self.resolution),int((p.y-self.ymin)/self.resolution)
    def cell_to_world(self,c): return Vec2(self.xmin+(c[0]+.5)*self.resolution,self.ymin+(c[1]+.5)*self.resolution)
    def in_bounds(self,c): return 0<=c[0]<self.width and 0<=c[1]<self.height
    def is_free(self,c,obstacles,radius):
        if not self.in_bounds(c): return False
        p=self.cell_to_world(c)
        if not(self.xmin+radius<=p.x<=self.xmax-radius and self.ymin+radius<=p.y<=self.ymax-radius): return False
        return not any(o.blocks_motion and point_in_expanded_obstacle(p,o,radius+.02) for o in obstacles)

_NEIGHBORS=((1,0,1.),(-1,0,1.),(0,1,1.),(0,-1,1.),(1,1,2**.5),(1,-1,2**.5),(-1,1,2**.5),(-1,-1,2**.5))
def _heuristic(a,b):
    dx,dy=abs(a[0]-b[0]),abs(a[1]-b[1]); return max(dx,dy)+(2**.5-1)*min(dx,dy)

def astar(grid,start,goal,obstacles,robot_radius,max_expanded=100000):
    s,g=grid.world_to_cell(start),grid.world_to_cell(goal)
    if not grid.is_free(s,obstacles,robot_radius): return PathResult(code="START_BLOCKED")
    if not grid.is_free(g,obstacles,robot_radius): return PathResult(code="GOAL_BLOCKED")
    heap=[(_heuristic(s,g),0.,s)]; came={}; costs={s:0.}; closed=set(); expanded=0
    while heap and expanded<max_expanded:
        _,cost,current=heapq.heappop(heap)
        if current in closed or cost>costs.get(current,math.inf): continue
        closed.add(current); expanded+=1
        if current==g:
            cells=[current]
            while current in came: current=came[current]; cells.append(current)
            cells.reverse(); return PathResult([grid.cell_to_world(c) for c in cells],"OK",expanded)
        for dx,dy,move_cost in _NEIGHBORS:
            n=(current[0]+dx,current[1]+dy)
            if not grid.is_free(n,obstacles,robot_radius): continue
            if dx and dy and (not grid.is_free((current[0]+dx,current[1]),obstacles,robot_radius) or not grid.is_free((current[0],current[1]+dy),obstacles,robot_radius)): continue
            new=cost+move_cost
            if new>=costs.get(n,math.inf): continue
            costs[n]=new; came[n]=current; heapq.heappush(heap,(new+_heuristic(n,g),new,n))
    return PathResult(code="NO_PATH",expanded=expanded)

def smooth_path(path,obstacles,radius):
    if len(path)<=2: return path
    result=[path[0]]; anchor=0
    while anchor<len(path)-1:
        nxt=len(path)-1
        while nxt>anchor+1:
            if not any(o.blocks_motion and segment_intersects_obstacle(path[anchor],path[nxt],o,radius+.03) for o in obstacles): break
            nxt-=1
        result.append(path[nxt]); anchor=nxt
    return result

def plan_world_path(world: WorldState,goal: Vec2,resolution: float,robot_radius: float,smooth: bool=True):
    grid=GridMap(world.bounds,resolution); obstacles=list(world.obstacles.values())
    result=astar(grid,world.robot.position,goal,obstacles,robot_radius)
    if not result.ok: return result
    result.path[0]=world.robot.position; result.path[-1]=goal
    if smooth: result.path=smooth_path(result.path,obstacles,robot_radius)
    return result
