from __future__ import annotations
from pathlib import Path
from typing import Any
from .base import BackendUnavailable
from .lightweight import LightweightBackend

class IsaacSimBackend(LightweightBackend):
    """Isaac Sim 4.5 programmatic-scene + G1 kinematic reference adapter.

    No module-level Isaac imports keep lightweight tests independent. Humanoid
    dynamics, contact grasp and RTX camera output are not validated by this file.
    """
    def __init__(self,config: dict[str,Any],simulation_app: Any=None):
        if simulation_app is None: raise BackendUnavailable("请由 scripts/isaac_entry.py 先创建 SimulationApp")
        super().__init__(config); self.app=simulation_app; self._np=None; self._isaac_world=None; self._g1=None; self._tomato_prims={}; self._obstacle_prims={}; self._cameras={}; self._render=bool(config.get("isaac",{}).get("render",True)); self._build_scene()
    def _build_scene(self):
        try:
            import numpy as np
            from omni.isaac.core.articulations import Articulation
            from omni.isaac.core.objects import FixedCuboid,VisualSphere
            from omni.isaac.core.utils import prims as prim_utils
            from omni.isaac.core.world import World
        except ImportError as exc: raise BackendUnavailable("未找到 Isaac Sim 4.5 omni.isaac.core API") from exc
        self._np=np; isaac=self.config.get("isaac",{}); usd=isaac.get("g1_usd_path","")
        if not usd or not Path(usd).is_file(): raise BackendUnavailable("请设置有效 isaac.g1_usd_path；项目不分发 G1 USD，也不用胶囊体冒充 G1")
        dt=float(self.config["simulation"]["dt"]); self._isaac_world=World(stage_units_in_meters=1.0,physics_dt=dt,rendering_dt=dt); self._isaac_world.scene.add_default_ground_plane()
        for o in self._world.obstacles.values():
            prim=FixedCuboid(prim_path=f"/World/Greenhouse/Obstacles/{o.id}",name=o.id,position=np.array([o.position.x,o.position.y,.5]),scale=np.array([o.half_extents.x*2,o.half_extents.y*2,1.]),color=np.array([.25,.48,.20])); self._isaac_world.scene.add(prim); self._obstacle_prims[o.id]=prim
        for t in self._world.tomatoes.values():
            self._tomato_prims[t.id]=VisualSphere(prim_path=f"/World/Greenhouse/Tomatoes/{t.id}",name=t.id,position=np.array([t.position.x,t.position.y,1.15]),radius=t.radius,color=np.array([.85,.05,.03]) if t.is_ripe else np.array([.1,.65,.12]))
        for b in self._world.baskets.values():
            FixedCuboid(prim_path=f"/World/Greenhouse/Baskets/{b.id}_base",name=f"{b.id}_base",position=np.array([b.position.x,b.position.y,.12]),scale=np.array([b.half_extents.x*2,b.half_extents.y*2,.2]),color=np.array([.55,.30,.08]))
        c=self._world.charger; FixedCuboid(prim_path="/World/Greenhouse/ChargingZone",name="charging_zone",position=np.array([c.x,c.y,.03]),scale=np.array([.8,.8,.05]),color=np.array([.9,.75,.05]))
        r=self._world.robot; prim_path=isaac.get("g1_prim_path","/World/G1"); prim_utils.create_prim(prim_path,usd_path=str(Path(usd).resolve()),translation=np.array([r.position.x,r.position.y,0.]))
        self._g1=Articulation(prim_path=prim_path,name="unitree_g1"); self._isaac_world.scene.add(self._g1); self._isaac_world.reset()
        if isaac.get("create_cameras",True): self._create_cameras()
    def _create_cameras(self):
        try:
            from omni.isaac.core.utils.rotations import euler_angles_to_quat
            from omni.isaac.sensor import Camera
        except ImportError: return
        np=self._np; xmin,ymin,xmax,ymax=self._world.bounds; r=self._world.robot
        specs={"top_down":(np.array([(xmin+xmax)/2,(ymin+ymax)/2,11.]),euler_angles_to_quat(np.array([90.,0.,0.]),degrees=True)),"ego":(np.array([r.position.x,r.position.y,1.45]),euler_angles_to_quat(np.array([0.,0.,0.]),degrees=True))}
        for name,(position,orientation) in specs.items():
            camera=Camera(prim_path=f"/World/Greenhouse/Cameras/{name}",position=position,orientation=orientation,resolution=(640,480)); camera.initialize(); self._cameras[name]=camera
    def _sync_robot(self):
        if self._g1 is None: return
        r=self._world.robot; self._g1.set_world_pose(position=self._np.array([r.position.x,r.position.y,0.]))
        if "ego" in self._cameras: self._cameras["ego"].set_world_pose(position=self._np.array([r.position.x,r.position.y,1.45]))
    def _sync_tomato(self,target_id,z):
        t=self._world.tomatoes[target_id]; prim=self._tomato_prims.get(target_id)
        if prim is not None: prim.set_world_pose(position=self._np.array([t.position.x,t.position.y,z]))
    def _advance(self):
        super()._advance()
        if self._isaac_world is not None: self._isaac_world.step(render=self._render)
        for oid,prim in self._obstacle_prims.items():
            o=self._world.obstacles[oid]
            if o.dynamic: prim.set_world_pose(position=self._np.array([o.position.x,o.position.y,.5]))
    def move_step(self,waypoint):
        result=super().move_step(waypoint); self._sync_robot(); return result
    def grasp(self,target_id):
        result=super().grasp(target_id)
        if result.ok: self._sync_tomato(target_id,1.25)
        return result
    def place(self,basket_id):
        result=super().place(basket_id)
        if result.ok: self._sync_tomato(result.details["target_id"],.35)
        return result
    def capture_rgba(self,view):
        if view not in self._cameras: raise BackendUnavailable(f"相机 {view} 未创建或 API 不支持")
        rgba=self._cameras[view].get_rgba()
        if rgba is None or getattr(rgba,"size",0)==0: raise BackendUnavailable(f"相机 {view} 尚无画面，请先 step(render=True)")
        return rgba
    def metadata(self):
        return {"backend":"isaac_sim_4.5_adapter","control_mode":"kinematic_reference","programmatic_greenhouse":True,"grscenes":False,"physical_g1_walking_validated":False,"physical_grasp_validated":False,"rtx_dual_camera_validated":False,"adapter_tested_in_this_delivery":False}
