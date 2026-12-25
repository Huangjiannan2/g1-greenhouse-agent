# 架构与执行语义

## 分层

```text
规则规划器 / OpenAI 兼容 LLM / ReAct 单动作基线
                    │ 仅输出 PlanStep
                    ▼
             MissionAgent 任务状态机
                    │ create_skill + 终态转换
                    ▼
       Skill.execute：前置条件 → 执行 → 后置条件
                    │ Backend 抽象接口
          ┌─────────┴──────────┐
          ▼                    ▼
 LightweightBackend      IsaacSimBackend
 真值 + 几何 + 运动学     程序化场景 + G1 运动学参考适配
```

高层规划器无权直接设置番茄、筐或机器人状态。技能只能通过后端接口行动；放置是否成功由 `verify_placement` 独立判断。

## 技能契约

`SkillResult` 有三种状态：

- `SUCCESS`：执行完成且所有后置条件通过。
- `RUNNING`：导航、等待等尚未完成，状态机下一仿真步继续。
- `FAILURE`：包含 `FailureReason(code, message, retryable, details)`。

前置条件失败不会调用底层动作；后置条件失败不会被计为技能完成。`retryable=true` 只表示允许状态机按 `mission.max_skill_attempts` 重试，不保证一定成功。

| 技能 | 关键前置条件 | 关键后置条件 |
|---|---|---|
| `navigate_to_row` | 扫描位有效 | 到达扫描位容差内 |
| `scan_tomato` | 在扫描位、夹爪空 | 选中可见成熟且在植株上的目标 |
| `approach_tomato` | 目标成熟、在植株、夹爪空 | 到达目标接近点 |
| `pick_tomato` | 成熟、可达、无遮挡、夹爪空 | `holding=target_id`、`status=held` |
| `transport_to_basket` | 持有目标、筐存在 | 到达筐接近点且未丢失目标 |
| `place_tomato` | 持有目标、筐可达且有容量 | 目标已释放、夹爪空 |
| `verify_placement` | ID 完整、目标已释放 | 几何在筐内、登记入筐、夹爪空 |
| `return_to_charger` | 夹爪空 | 到达充电区且 `charging=true` |

可用 `python -m g1_greenhouse_agent contracts` 导出程序内的契约描述。

## A* 与动态障碍

- 栅格分辨率来自 `grid.resolution`，八邻域移动，禁止穿过障碍物角点。
- 障碍物按机器人半径膨胀，启发函数为 octile distance。
- 路径平滑仍逐段做膨胀矩形碰撞检测。
- 动态障碍进入剩余路径时触发 `REPLAN`。
- 重规划有 0.4 秒冷却，避免每个仿真步振荡重算。
- 动态障碍覆盖起点/终点或暂时无路时执行有上限的 `DYNAMIC_WAIT`。
- `blocked_replan_limit`、`dynamic_wait_limit` 和全局 `max_steps` 共同限制恢复过程。

轻量后端的动态障碍是按速度更新的矩形真值，不是人体识别或物理行人模型。

## 感知与放置验证

扫描采用距离检查和线段—矩形遮挡测试。成熟度来自仿真真值，轻量后端用它代替视觉分类器；因此这里的测试证明的是**任务选择和验证逻辑**，不是视觉模型准确率。

VLM 的唯一接口是候选排序。`apply_auxiliary_ranking` 会丢弃场景外 ID，并保持原检测的成熟度、置信度和位置不变。

放置分两个阶段：

1. `place_tomato` 只确认释放动作及夹爪为空。
2. `verify_placement` 检查目标坐标是否在筐的二维边界内、状态是否为已释放，然后才写入 `contents` 并将状态改为 `in_basket`。

`failure_injection.placement_offset` 可模拟动作返回释放但目标落在筐外的情况。

## 事件与回放

重要事件包括 `MISSION_STARTED`、`STATE_CHANGED`、`SKILL_STARTED`、`SKILL_RESULT`、`PATH_PLANNED`、`REPLAN`、`DYNAMIC_WAIT`、`SCAN_OBSERVATION`、`GRASP_ATTEMPT`、`PLACE_ATTEMPT`、`PLACEMENT_VERIFICATION`、`ROBOT_DOCKED` 和 `MISSION_FINISHED`。

每条事件含序号、仿真时间、类型、消息、级别和结构化数据。写盘采用同步 flush，进程异常时也尽量保留已有记录。

回放读取原目录的配置快照和 manifest，以相同种子重跑，并比较成功状态、失败码、步数、目标 ID、机器人位置、持有/充电状态、所有番茄状态与位置、筐内容和重规划次数。它不比较墙钟时间，也不声称能恢复 Isaac 物理引擎的每一个接触状态。

## 批量评测

`randomize_config` 使用局部 `random.Random(seed)`，不使用全局随机数。规则与 ReAct 对每个种子执行相同的成熟度位置微扰、动态障碍、采摘故障和筐占用组合。报告是描述性统计；当前 ReAct 是确定性规则动作基线，两种模式的成功轨迹应一致，主要区别是规划调用次数与事件轨迹。
