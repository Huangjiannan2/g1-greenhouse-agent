# Isaac Sim 4.5 / Unitree G1 接入

## 当前状态

本仓库的 Isaac 文件是**未在本机运行验证的适配代码**。交付环境未安装 Isaac Sim 4.5，也没有可合法分发的 Unitree G1 USD。不要用轻量后端 pytest 通过来推断 Isaac 中的物理任务已通过。

已经写出的适配内容：

- 在 `scripts/isaac_entry.py` 中最先创建 `SimulationApp`，避免普通 Python 导入顺序问题。
- 通过 `omni.isaac.core` API 创建地面、作物床、番茄、筐、充电区和动态矩形障碍。
- 从配置指定的本地 USD 创建 `/World/G1` articulation，不使用 GRScenes，也不以胶囊体替代 G1。
- 创建 `top_down` 和 `ego` 两个 Camera prim，提供 `capture_rgba` 接口。
- 复用轻量后端的真值模型、技能契约和任务状态机。

未验证/未实现为物理能力的部分：G1 关节级步态与平衡、全身机械臂轨迹、真实夹爪与番茄接触、基于 RGB/Depth 的成熟度检测、物理碰撞下的导航、RTX 双相机 MP4 编码以及 Sim2Real。

## 准备

1. 安装 Isaac Sim 4.5，确认其自带 `python.bat` 可以启动。
2. 准备与 Isaac 4.5 兼容的 Unitree G1 USD 及其依赖资产。
3. 将 `configs/isaac_sim.yaml` 中的 `isaac.g1_usd_path` 改为绝对路径。
4. 在 Isaac 自带 Python 中安装最小依赖和本包，例如：

```powershell
& "C:\isaacsim-4.5.0\python.bat" -m pip install PyYAML
# scripts/isaac_entry.py 已把 src 加入 sys.path，不强制安装本包。
```

5. 启动：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_isaac.ps1 `
  -IsaacSimPath "C:\isaacsim-4.5.0"
```

## `control_mode: kinematic_reference` 的含义

二维后端计算下一步位置后，适配器更新 G1 根节点；采摘和放置更新番茄 prim 的高度/位置。该模式用于检查 USD 是否能加载、场景组织、事件流和状态机连接，不输出关节力矩，也不证明物理可行。

`capture_rgba(view)` 只提供单帧接口。轻量后端的 `dual_view.mp4` 是 Pillow 绘制的任务示意图，不是 Isaac 相机画面。若要生成 RTX 成片，应在每次 `world.step(render=True)` 后同步读取两个相机、检查时间戳与尺寸，再交给编码器，并进行实际运行验证。

## 升级为物理 G1 的建议顺序

1. **资产验收**：检查 G1 articulation 根节点、关节名称、驱动、质量和碰撞体；冻结根节点仅做渲染测试。
2. **底层控制**：实现 `locomotion_controller` 和 `arm_controller`，将 `move_step` 改为速度/轨迹命令，不再直接设置根节点位姿。
3. **末端与夹爪**：根据真实末端坐标计算可达性和采摘姿态，使用接触/关节状态辅助判断滑脱。
4. **感知**：用相机检测替换真值成熟度输入，但保留独立几何放置验证和遮挡测试。
5. **安全限制**：加入关节限位、自碰撞、作物床碰撞、夹爪力和跌倒检测，失败必须映射为结构化原因。
6. **回归**：同一批种子同时跑运动学与物理后端，分别报告成功率，不混用指标。

Isaac 4.5 的具体 Python API 可能随安装包/扩展配置变化。首次运行应保留完整控制台日志，优先修正资产和 API 兼容性，再调任务参数。
