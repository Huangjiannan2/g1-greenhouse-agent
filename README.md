# g1-greenhouse-agent

面向 **Isaac Sim 4.5 + Unitree G1** 的可复现智慧温室巡检采摘工程。默认后端无需 Isaac Sim，可在普通 Python 中验证完整任务逻辑；Isaac 适配层程序化生成温室并加载用户提供的 G1 USD，**不依赖 GRScenes**。

> 验证边界：Windows/Python 3.13 的轻量后端、pytest、双视角 MP4、失败回放和批量评测已实测。当前环境没有 Isaac Sim 4.5 和 G1 USD，因此 Isaac 文件仅有适配代码，未做运行验证；运动学适配不等于 G1 物理行走或接触抓取已经实现。详见 [验证清单](docs/verification.md)。

## 1. 任务闭环

默认规则规划器给出以下高层计划，任务状态机逐步检查执行结果：

1. 从充电区导航到作物行间的扫描位。
2. 扫描番茄，只选择可见且成熟的目标，未成熟果实会被拒绝。
3. 接近目标，检查可达范围、视线和夹爪状态后采摘。
4. 搬运到收集筐并释放。
5. **独立验证**目标几何位置在筐内、目标已释放、夹爪为空，再登记入筐。
6. 返回充电区并确认 `charging=true`。

每个技能都有前置条件、后置条件以及结构化失败码。LLM 只能生成受 schema 和技能顺序约束的高层计划，不能绕过技能契约或直接写仿真状态。VLA/Diffusion Policy 是显式依赖注入接口，未配置 runtime 时会报 `POLICY_NOT_IMPLEMENTED`，不会静默回退。

## 2. 快速开始（Windows PowerShell）

在本目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_env.ps1
powershell -ExecutionPolicy Bypass -File scripts/run_tests.ps1
powershell -ExecutionPolicy Bypass -File scripts/run_demo.ps1 -Video
```

运行 ReAct 基线：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_demo.ps1 -Mode react -Output runs/react_demo
```

批量随机评测（规则与 ReAct 使用相同种子）：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_benchmark.ps1 -Runs 12 -Seed 1000
```

回放一次运行并比较完整结果签名，失败运行同样适用：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/replay_failure.ps1 `
  -RunDir runs/demo -Output runs/demo_replay
```

也可以直接使用虚拟环境中的 CLI：

```powershell
.venv\Scripts\python.exe -m g1_greenhouse_agent run --config configs/default.yaml --output runs/demo --video
.venv\Scripts\python.exe -m g1_greenhouse_agent contracts
```

CLI 返回码：`0` 成功，`2` 任务逻辑失败，`3` 回放不一致，`4` 配置/依赖/后端错误。

## 3. 异常场景

```powershell
# 全是未成熟果实：NO_RIPE_TARGET
.venv\Scripts\python.exe -m g1_greenhouse_agent run --config configs/scenarios/unripe_only.yaml --output runs/unripe

# 遮挡：TARGET_OCCLUDED
.venv\Scripts\python.exe -m g1_greenhouse_agent run --config configs/scenarios/occlusion.yaml --output runs/occlusion

# 首次采摘滑脱后重试成功
.venv\Scripts\python.exe -m g1_greenhouse_agent run --config configs/scenarios/grasp_failure.yaml --output runs/grasp_retry

# 动态障碍、A* 重规划与暂时等待
.venv\Scripts\python.exe -m g1_greenhouse_agent run --config configs/scenarios/dynamic_obstacle.yaml --output runs/dynamic

# 筐已占用：BASKET_OCCUPIED，不伪造入筐成功
.venv\Scripts\python.exe -m g1_greenhouse_agent run --config configs/scenarios/occupied_basket.yaml --output runs/occupied

# 释放位置偏出筐：PLACEMENT_NOT_VERIFIED
.venv\Scripts\python.exe -m g1_greenhouse_agent run --config configs/scenarios/bad_placement.yaml --output runs/bad_place
```

对应 pytest 还覆盖连续采摘失败、放置动作重试、A* 无路、LLM 计划校验、VLA 未配置、VLM 权限边界和 MP4 实际写盘。

## 4. 运行产物

每次运行目录包含：

- `resolved_config.yaml`：实际使用的完整配置，支持 `extends` 后的结果快照。
- `run_manifest.json`：种子、规划模式、后端和验证范围。
- `events.jsonl`：带仿真时间和序号的同步事件日志。
- `summary.json`：成功状态、结构化失败、机器人/番茄/筐终态、指标及结果签名。
- `dual_view.mp4`：使用 `--video` 时生成的俯视 + 第一视角**示意录像**。
- `replay_report.json`：回放目录中生成，逐项对照原运行。

批量评测另生成 `benchmark.json` 和 `benchmark.csv`。这里的“回放”是确定性重仿真与终态签名比较，不是 Isaac 物理状态的逐帧恢复。

## 5. 目录

```text
g1-greenhouse-agent/
├── configs/                 # 默认、Isaac、LLM 与异常场景 YAML
├── docs/                    # 架构、Isaac 接入、验证范围、扩展说明
├── scripts/                 # Windows PowerShell 启动脚本 + Isaac 入口
├── src/g1_greenhouse_agent/
│   ├── backend/             # 轻量后端与 Isaac Sim 4.5 适配层
│   ├── planning/            # 规则、OpenAI 兼容 LLM、ReAct 规划器
│   ├── policy/              # VLA/Diffusion/VLM 接口
│   ├── skills/              # 技能契约与八个可复现脚本技能
│   ├── agent.py             # 任务状态机
│   ├── astar.py             # 八邻域 A* 与路径平滑
│   ├── evaluation.py        # 配对种子批量评测
│   ├── recording.py         # 双视角 MP4
│   ├── replay.py            # 成功/失败回放
│   └── runner.py            # 运行产物编排
└── tests/                   # pytest 单元与端到端测试
```

## 6. LLM、ReAct 与策略接口

默认 `planner.type: rule`，完全离线。`configs/llm.yaml` 演示 OpenAI 兼容 `/chat/completions` 高层规划；密钥只从环境变量 `G1_LLM_API_KEY` 读取。请求失败或输出不合法时默认记录事件并回退到规则规划器，`allow_fallback: false` 可禁止回退。

当前 ReAct 对照是**确定性的单动作观察—行动控制器**，与规则规划器共用相同技能、后端和种子；它不是一次外部 LLM ReAct  benchmark，也不应据此宣称大模型优劣。若接入真实模型，应保持同一技能契约并单独报告模型、提示词和调用参数。

策略接口位于 `policy/contracts.py`：动作类型支持脚本技能、关节位置、末端增量和动作块。VLM 接口只能重排已可见候选，不能修改成熟度、遮挡结果或放置几何验证。

## 7. Isaac Sim 4.5 / G1

先阅读 [Isaac 接入文档](docs/isaac_sim.md)，准备 Unitree G1 USD，并填入 `configs/isaac_sim.yaml` 的 `isaac.g1_usd_path`。然后运行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_isaac.ps1 -IsaacSimPath "C:\isaacsim-4.5.0"
```

适配器会创建地面、作物床、番茄、收集筐、充电区、G1 和双相机，复用同一任务状态机。当前实现是**运动学参考适配**：移动根节点和番茄 prim 来验证任务编排。G1 步态、全身控制、夹爪接触、遮挡来自真实相机、RTX 双视角成片以及 Sim2Real 均不在已验证范围内。
