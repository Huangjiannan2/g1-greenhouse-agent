# 扩展 VLA / Diffusion Policy

底层默认使用 `skills/scripted.py` 中的确定性技能。学习策略接口位于 `policy/contracts.py`，核心类型为：

- `PolicyObservation`：世界状态以及可选 RGB、Depth、本体状态。
- `PolicyAction`：`scripted_skill`、`joint_positions`、`end_effector_delta` 或 `action_chunk`。
- `LowLevelPolicy`：`reset(observation)` 与 `act(observation)`。
- `VLAPolicy` / `DiffusionPolicy`：接收外部已加载 runtime 的适配器。

示例：

```python
from g1_greenhouse_agent.policy import PolicyObservation, VLAPolicy

observation = PolicyObservation(world=backend.snapshot())
policy = VLAPolicy(checkpoint="runs/vla.ckpt", runtime=my_loaded_runtime)
policy.reset(observation)
action = policy.act(observation)
```

`runtime` 必须由调用方显式加载，并返回 `PolicyAction`。未注入时抛出带 `POLICY_NOT_IMPLEMENTED` 的 `PolicyUnavailable`，避免把学习策略失败悄悄替换成脚本成功。

将学习动作接入物理后端时，还需要：

1. 在技能中保留原有前置/后置条件，学习策略只负责动作生成。
2. 为动作块增加 horizon、维度、坐标系、单位和关节顺序校验。
3. 限制单步速度/位置增量，处理超时、NaN 和策略服务断连。
4. 将失败映射为新的结构化代码，例如 `POLICY_TIMEOUT`、`POLICY_INVALID_ACTION`。
5. 分别记录脚本策略与学习策略的评测结果，不把接口测试当成模型性能测试。

VLM 只允许通过 `VLMRanker` 对现有可见候选排序。它不能把未成熟改为成熟、把遮挡目标变为可见，也不能替代放置几何验证。
