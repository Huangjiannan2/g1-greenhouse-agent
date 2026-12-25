# 实测与未实测清单

验证日期：2026-11-25。最终实测环境：Windows、PowerShell 7.6.4、Python 3.13.18。开发过程中也在 Linux/Python 3.12.11 跑过同一套 23 项测试。

## 已实际执行

| 项目 | 实际结果 | 证据 |
|---|---|---|
| 全部 pytest | **23 passed** | `pytest_console.txt`、`tests/` |
| 覆盖率 | 总体 **88%**；轻量后端和 A* 均为 100%，总覆盖率包含未运行的 Isaac 适配分支 | `coverage_console.txt` |
| 默认完整任务 | 成功，144 次技能执行、8 个技能完成、仿真 14.5 s；目标在筐内、夹爪空、返回后 `charging=true` | `runs/demo/summary.json` |
| 双视角录像 | 实际写出 1280×480、10 fps、49 帧 MP4 | `runs/demo/dual_view.mp4` |
| 动态障碍 | 成功完成，2 次重规划、25 次短暂等待，最终返回充电区 | `runs/dynamic_obstacle/summary.json` |
| 永久采摘失败 | 连续 3 次结构化 `GRASP_FAILED` 后失败，没有伪造持有状态 | `runs/grasp_failure/events.jsonl` |
| 失败回放 | `matched=true`，失败码、43 步、机器人位置、番茄/筐状态等签名一致 | `runs/grasp_failure_replay/replay_report.json` |
| 配对批量评测 | 12 个种子 × 2 模式，共 24 次；规则/ReAct 各成功 10 次，成功率 83.33% | `runs/benchmark/benchmark.json`、`benchmark.csv` |
| YAML | 10 个配置文件全部完成继承展开与校验 | `configs/` |
| PowerShell | `setup_env.ps1`、`run_tests.ps1`、`run_demo.ps1`、`run_benchmark.ps1`、`replay_failure.ps1` 均实际调用成功 | 对应控制台记录 |

批量评测中每种模式的另外 2 次失败都是配置按 10% 概率故意注入的 `BASKET_OCCUPIED`。加入重规划冷却后，同一组种子没有非预期的重规划失败。样本量很小，且 ReAct 是确定性单动作基线，因此这些数字只用于回归，不用于论证 LLM/ReAct 算法优劣。

pytest 覆盖的异常与接口包括：

- 全未成熟、遮挡、单次/连续采摘滑脱、放置动作重试、筐占用、释放位置偏出筐。
- A* 绕障、封闭墙体无路、动态重规划。
- 成功与失败回放、事件 JSONL、配对随机评测。
- 技能前置条件失败、LLM schema/顺序校验、LLM 离线回退。
- VLA runtime 缺失的显式失败、VLM 只能排序不能改写真值。
- MP4 实际写盘、普通 Python 下 Isaac 后端不会伪造可用状态。

复现命令：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_tests.ps1 -Coverage
powershell -ExecutionPolicy Bypass -File scripts/run_demo.ps1 -Video
powershell -ExecutionPolicy Bypass -File scripts/run_benchmark.ps1 -Runs 12 -Seed 1000
powershell -ExecutionPolicy Bypass -File scripts/replay_failure.ps1 -RunDir runs/grasp_failure -Output runs/grasp_failure_replay
```

## 仅有适配代码或接口，未做相应实机/模型验证

| 功能 | 状态 |
|---|---|
| Isaac Sim 4.5 场景创建和 G1 USD 加载 | 有代码，**未运行**；当前环境无 Isaac Sim 和 G1 资产 |
| G1 物理行走、平衡、关节控制 | 未实现为已验证能力；当前仅运动学根节点参考适配 |
| 真实夹爪、接触采摘、滑脱物理检测 | 未验证；轻量后端是几何状态和故障注入 |
| Isaac RTX 双视角录像 | 只有双 Camera 和单帧 `capture_rgba` 接口，未验证成片 |
| 真实 LLM HTTP 规划请求 | schema、顺序校验和离线回退已测；未调用外部 LLM |
| 外部 LLM 的 ReAct 对比 | 未做；当前是确定性单动作 ReAct 控制器 |
| VLA / Diffusion Policy 模型推理 | 只有依赖注入接口；无 checkpoint、无 runtime、无性能结果 |
| VLM 成熟度识别 | 未调用模型；只测试辅助排序接口的权限边界 |
| 真实机器人 / Sim2Real | 未做 |

## 不能从测试结果推出的结论

- 轻量后端成功不代表 Isaac 物理仿真成功，更不代表真实 G1 能完成任务。
- 真值成熟度扫描不代表视觉识别准确率；遮挡测试验证的是几何与任务选择逻辑。
- 确定性回放一致不代表任意物理引擎都能逐帧恢复接触状态。
- MP4 是任务状态的双视角示意图，不是 Isaac RTX 渲染证据。
