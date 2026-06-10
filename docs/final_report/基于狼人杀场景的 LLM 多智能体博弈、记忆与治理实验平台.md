# 基于狼人杀场景的 LLM 多智能体博弈、记忆与治理实验平台

## 一、项目背景与问题定义

### 1.1 项目定位

本项目以狼人杀为实验场景，构建了一个面向大语言模型智能体的多智能体不完全信息博弈实验平台。

项目并非单纯实现一个狼人杀小游戏，而是利用狼人杀中的多角色、信息不对称、阵营对抗、语言博弈和投票决策等特点，验证 LLM Agent 在复杂规则环境下的推理、协作、欺骗识别、记忆积累和行为治理能力。

因此，本项目的核心定位可以概括为：

**基于狼人杀场景的 LLM 多智能体博弈、记忆与治理实验平台。**

### 1.2 问题定义

在多智能体系统中，多个 Agent 往往具有不同目标、不同信息来源和不同决策策略。相比单 Agent 问答或工具调用，多 Agent 场景更关注系统能否在复杂交互中保持稳定、可信和可评测。

狼人杀正好提供了一个典型的不完全信息博弈环境：

* 狼人、预言家、女巫、猎人、守卫和平民具有不同目标和行动空间；
* 每个玩家只能看到自身合法可见的信息，不能获取完整全局状态；
* Agent 需要通过发言、投票和夜间行动持续影响局势；
* 系统需要记录完整过程，用于回放、审计和批量评测。

因此，本项目要解决的核心问题是：

**如何让 LLM Agent 在严格信息隔离和规则约束下，完成可信、可追踪、可复盘、可评测的隐藏身份博弈。**

![fig1](./fig/狼人杀作为%20Multi-Agent%20Arena%20的场景价值图.png)

### 1.3 核心挑战

围绕上述问题，项目主要面对六类挑战：

| 挑战            | 说明                                                  |
| --------------- | ----------------------------------------------------- |
| 统一 Agent 架构 | 避免为每个角色硬编码独立逻辑，用统一框架承载不同角色  |
| 信息隔离        | 保证每个 Agent 只能看到自身合法可见的信息             |
| 长流程记忆      | 支持 Agent 利用本局历史和跨局经验进行持续推理         |
| 行为治理        | 约束 LLM 输出，处理格式错误、非法行动和 fallback 行为 |
| 回放审计        | 记录发言、投票、行动和裁决过程，支持事后检查          |
| 批量评测        | 通过多局实验统计胜率、存活率、fallback 率等指标       |

### 1.4 成果呈现逻辑

本成果报告不采用简单的功能清单路线，而采用“证据链路线”展示系统价值。

具体来说，报告将围绕以下链路展开：

**问题定义 → 统一 Agent 架构 → 信息隔离与规则裁决 → 记忆与行为治理 → 回放审计 → 批量评测**

这条链路对应系统的核心价值：项目不仅能够运行一局 AI 狼人杀，还能够证明每个 Agent 在什么信息条件下做出了什么行为，系统如何约束这些行为，过程如何被记录和回放，结果如何被统计和评估。

因此，本项目的成果重点不是“实现了哪些页面”，而是形成了一个可运行、可追踪、可复盘、可评测、可治理的 LLM 多智能体实验闭环。

![fig2](./fig/成果证据链图.png)

## 二、核心方法：统一 Agent Harness，而不是角色硬编码

### 2.1 设计思路

本项目的核心方法是：**用统一的 `PlayerAgent + AgentHarness` 承载所有角色行动，用角色策略、可见信息和规则约束表达角色差异，而不是为每个身份硬编码一套独立 Agent。**

从运行方式看，所有玩家首先进入同一个 `PlayerAgent.act()`，再由它选择是否进入 Harness 主流程。正式运行时，系统优先使用 Harness 模式；旧版角色 Agent 仅作为兼容方案保留。

```text
function PlayerAgent.act(observation, game_state):
    if harness is enabled:
        return AgentHarness.run_turn(observation, game_state)

    if legacy_mode is enabled:
        return LegacyRoleAgent.act(observation)

    return PromptBuilder -> LLM -> ActionParser
```

`AgentHarness` 是真正的运行时中枢。它并不只是包装一次 LLM 调用，而是把观察构造、记忆更新、策略规划、模型生成、动作解析、合法性校验、fallback 处理和决策追踪统一到同一条流水线中。

这种设计将“角色差异”从 Agent 类数量中剥离出来，转移到三个更清晰的边界中：

1. **角色策略层**：`RolePolicyFactory` 根据角色创建 `WerewolfPolicy`、`SeerPolicy`、`WitchPolicy`、`GuardPolicy`、`HunterPolicy` 或 `VillagerPolicy`，生成行动建议和约束；
2. **信息视角层**：`ObservationBuilder` 和 `InformationFilter` 根据玩家身份构造公开状态与私有状态，保证 Agent 只看到合法信息；
3. **规则治理层**：`ActionParser`、`ActionValidator` 和 `GameEngine.apply_action()` 对 LLM 输出进行解析、修复、校验和最终裁决。

因此，系统本质上不是“六个写死的角色脚本”，而是一套可复用、可扩展、可观测、可治理的多智能体运行框架。

![fig3](./fig/统一%20Agent%20Harness%20总体架构图.png)


### 2.2 决策链路

统一 Harness 将 Agent 决策拆解为八个标准阶段，对应 `AgentHarness.run_turn()` 中的主流程：

| 阶段 | 抽象操作 | 作用 |
| --- | --- | --- |
| Stage 1 Observation Construction | 构造玩家视角 | 从真实 `GameState` 中按当前玩家身份构造 `AgentObservation` |
| Stage 2 Memory Update | 更新本局记忆 | 根据公开历史更新结构化记忆 |
| Stage 3 Reasoning Pipeline | 结构化分析 | 从公开声明、票型、怀疑关系中形成分析结果 |
| Stage 4 Role Policy Planning | 角色策略规划 | 根据角色策略生成行动建议和约束 |
| Stage 5 LLM Call | 模型生成 | 将角色、局势、记忆、策略建议注入 Prompt 并调用模型 |
| Stage 6 Parse + Validate | 解析与校验 | 解析模型输出，并执行本地校验、修复或 fallback |
| Stage 7 Decision Trace | 决策追踪 | 记录最终行动、重试次数、fallback、latency、token 和修复元数据 |
| Stage 8 Memory Result Update | 结果回写 | 将行动结果写回本局记忆，供后续回合使用 |

这条链路的关键价值在于：LLM 输出不会直接修改游戏状态。模型只能输出一个候选动作，该动作必须先转成结构化 `Action`，再经过 Harness 层和 GameEngine 层的校验，最终才能进入状态更新。

完整流程可以用如下伪代码表示：

```text
function run_turn(player, true_state, public_history):
    observation = build_observation(
        true_state,
        player,
        public_history,
        visible_scope = player.role
    )

    memory = update_memory(player.agent_id, observation, public_history)
    analysis = analyze_public_signals(observation, memory)

    policy = create_role_policy(player.role)
    plan = policy.plan(observation, memory, analysis)
    constraints = policy.constraints(observation, memory)

    prompt = build_prompt(
        observation,
        memory,
        analysis,
        plan,
        constraints
    )

    raw_output = call_llm(prompt)
    action = parse_and_validate(raw_output, observation, memory)
    action = enforce_public_message_safety(action, observation)

    trace = build_decision_trace(
        observation,
        memory,
        analysis,
        plan,
        raw_output,
        action
    )

    save_memory_result(player.agent_id, trace)
    return action
```

随后，游戏引擎会再次校验 `action_type`、`target`、发言内容、玩家存活状态、发言顺序和自由讨论回合 ID。只有通过最终校验的动作，才能改变游戏状态。

![fig4](./fig/AgentHarness%20八阶段决策流水线图.png)

### 2.3 角色差异的实现方式

在统一框架下，不同角色的差异主要来自**策略、信息和动作空间**，而不是来自独立 Agent 类。

第一，角色策略由 `RolePolicyFactory` 管理。它根据角色选择对应策略类，再输出行动建议和约束：

```text
function create_role_policy(role):
    if role == "werewolf": return WerewolfPolicy()
    if role == "seer":     return SeerPolicy()
    if role == "witch":    return WitchPolicy()
    if role == "guard":    return GuardPolicy()
    if role == "hunter":   return HunterPolicy()
    return VillagerPolicy()
```

| 角色 | 策略类 | 主要策略含义 |
| --- | --- | --- |
| 狼人 | `WerewolfPolicy` | 夜晚按收益选择击杀目标，白天以好人视角伪装发言 |
| 预言家 | `SeerPolicy` | 维护查验链，发言时优先说明真实查验结果 |
| 女巫 | `WitchPolicy` | 根据药物状态和刀口信息决定救人、毒人或跳过 |
| 守卫 | `GuardPolicy` | 考虑不能连守，优先保护已验证好人或关键角色 |
| 猎人 | `HunterPolicy` | 根据触发状态和证据选择是否开枪 |
| 平民 | `VillagerPolicy` | 只能基于公开信息推理，避免无证据跟风 |

第二，信息差异由 Observation 构造阶段体现。每个玩家都从同一个真实状态中生成观察，但不同角色只能获得各自合法可见的信息：

```text
function build_private_state(role, true_state, player):
    private_state = {}

    if role == "werewolf":
        private_state.known_teammates = alive_werewolves_except(player)

    if role == "seer":
        private_state.seer_results = player_known_check_results()

    if role == "witch":
        private_state.has_antidote = true_state.witch_has_antidote
        private_state.has_poison = true_state.witch_has_poison
        private_state.night_kill_target = visible_if_rule_allows()

    if role == "guard":
        private_state.last_guard_target = true_state.guard_last_target

    if role == "hunter":
        private_state.has_shoot_ability = true_state.hunter_has_shoot

    return private_state
```

* 狼人获得 `known_teammates` 和 `wolf_team`；
* 预言家获得 `seer_results`；
* 女巫获得解药、毒药和可配置的刀口可见信息；
* 守卫获得上次守护目标；
* 猎人获得是否仍有开枪能力；
* 平民不会获得任何隐藏身份或技能信息。

这意味着狼人和村民虽然走同一个 `AgentHarness.run_turn()`，但二者拿到的 `AgentObservation` 不同，Prompt 中可注入的信息不同，可选动作也不同。

第三，Prompt 不是简单拼接角色名，而是由 Harness 根据角色、阶段、记忆和策略建议动态生成：

```text
function build_prompt(observation, memory, analysis, plan, constraints):
    system_prompt = [
        role_identity_rule(observation.role),
        private_info_safety_rule(observation.role),
        game_term_constraints(),
        output_json_schema(observation.phase)
    ]

    user_prompt = [
        current_phase_and_player_id(),
        available_actions_and_legal_targets(),
        role_private_facts(observation.private_state),
        structured_memory(memory),
        long_term_memory_with_safety_boundary(),
        role_policy_suggestion(plan),
        required_output_format()
    ]

    return system_prompt, user_prompt
```

例如，狼人会收到“不能暴露队友”的约束，预言家只能报告自己真实查验过的结果，守卫会被提醒不能连续守护同一人。长期记忆也被明确限制为经验参考，不能被当作本局身份事实。

第四，动作空间由 `InformationFilter._get_available_actions()`、`_get_legal_targets()` 和 `GameEngine.get_legal_targets()` 共同限制。例如夜晚狼人只能击杀合法目标，预言家不能查验自己，投票目标必须来自存活玩家或弃票目标，自由讨论阶段还必须匹配当前预设讨论回合。

### 2.4 方法价值

LLM 在多智能体博弈中会出现格式错误、字段错名、目标非法、发言泄露私有信息、无证据投票等问题。因此，本项目没有把模型输出当作可信动作，而是设计了多层治理机制。

动作治理流程可以用如下伪代码表示：

```text
function parse_and_validate(raw_output, observation, memory):
    if raw_output is empty:
        return fallback("empty_output")

    action_json = extract_json(raw_output)
    if action_json is invalid:
        return fallback("json_parse_error")

    normalized = normalize_fields(action_json)
    validation = validate_action(normalized, observation, memory)

    if validation.ok:
        return build_action(
            normalized,
            source = "llm_raw_or_parser_normalized"
        )

    repaired = deterministic_repair(normalized, validation.errors)
    if repaired.ok:
        return build_action(
            repaired,
            source = "deterministic_repair"
        )

    return fallback("validation_failed")
```

校验重点包括：

* `action_type` 是否在当前可用动作中；
* `target` 是否属于合法目标；
* `speak/discuss` 是否包含非空公开发言；
* 狼人发言是否泄露狼队友或狼人身份；
* 非预言家是否伪造查验信息；
* 守卫是否连守、女巫是否重复用药、猎人是否具备开枪条件；
* 投票是否存在明显无证据跟风。

公开发言还会经过额外的安全防线：

```text
function enforce_public_message_safety(action, observation):
    if action.public_message contains private_info_leak:
        action.public_message = safe_public_message()
        action.source = "deterministic_repair"
        action.repair_reason = "public_message_private_info_leak"

    return action
```

如果解析或校验无法修复，系统会生成最安全的兜底动作，并在 `Action` 中写入 `is_fallback`、`parsed_success`、`repair_reason`、`validation_errors`、`original_action` 和 `final_action` 等元数据。这样一来，fallback 不会被静默吞掉，而是成为可审计的决策证据。

![fig5](./fig/LLM%20输出治理漏斗图.png)

这套机制带来了以下工程价值和实验价值：

| 价值 | 实现方式 | 说明 |
| --- | --- | --- |
| 可扩展 | 统一入口 + 角色策略工厂 | 新增角色主要增加策略、Prompt 和规则约束，而不是重写整套 Agent |
| 可测试 | 固定 Harness 流程 | 所有角色走同一条链路，便于统一测试、回放和对比 |
| 可审计 | 决策轨迹 + LLM 输入输出日志 + action 元数据 | 每次行动都能追溯 Observation、Prompt、raw output、解析结果和 fallback 情况 |
| 可治理 | 解析、校验、修复、fallback 分层处理 | 格式错误、非法目标、私有信息泄露和无效动作可以集中处理 |
| 可迁移 | `AgentObservation`、`MemoryState`、`ActionPlan` 抽象 | 框架不绑定某一个角色脚本，可迁移到其他多角色不完全信息任务 |

因此，本项目的核心方法不是简单调用 LLM 生成狼人杀发言，而是构建了一套面向多智能体不完全信息博弈的通用运行框架。该框架把角色策略、信息隔离、规则裁决、异常治理、决策追踪和记忆更新统一到同一条链路中，为后续的回放审计和批量评测提供了基础。

## 三、系统闭环：从运行、追踪到复盘评测

### 3.1 闭环设计思路

在统一 Agent Harness 的基础上，系统进一步形成了完整的前后端闭环。后端负责对局运行、Agent 调度、行为治理、事件记录、记忆更新和指标汇总；前端则通过 Live、History、Memory、Reports 四个视图，将系统运行过程和评测结果可视化呈现。

因此，本项目不是只实现了一个 Agent 决策模块，而是围绕狼人杀对局构建了从“运行”到“记录”，再到“复盘”和“评测”的完整链路。

系统闭环可以概括为：

```text
GameEngine
  → AgentHarness
  → Action Validation
  → Game Event Log
  → Memory Update
  → Review
  → Reports
  → Frontend Views
```

其中，GameEngine 维护游戏状态，AgentHarness 负责生成候选动作，规则校验模块保证动作合法，日志系统记录完整过程，Memory 模块沉淀 Agent 经验，Review 和 Reports 模块用于复盘与评测，前端四个视图则将这些证据呈现给用户。

![fig6](./fig/系统闭环总览图.png)

### 3.2 后端闭环：从游戏状态到评测报告

后端是系统闭环的运行核心。游戏引擎负责维护完整对局状态，包括昼夜阶段、玩家存活、角色技能、发言顺序、自由讨论、投票结果和胜负结算。

当轮到某个玩家行动时，系统会根据当前真实状态构造该玩家合法可见的 Observation，再调用统一 Agent Harness 生成候选动作。候选动作不会直接进入游戏状态，而是需要经过解析、校验、修复或 fallback 处理，最终由 GameEngine 完成规则裁决。

与此同时，系统会记录每一次关键事件，包括：

* Agent 接收到的 Observation；
* LLM 原始输出；
* ActionParser 解析结果；
* RuleEngine 校验结果；
* 最终执行的 Action；
* fallback、repair、latency、token 等元数据；
* 发言、投票、夜间行动和胜负结算事件。

这些记录构成后续 History 回放、Review 复盘和 Reports 指标统计的数据基础。由此，后端不只是提供接口，而是形成了“状态推进—Agent 决策—规则裁决—事件记录—记忆更新—结果评测”的闭环。

### 3.3 前端闭环：四个视图承接四类证据

前端不是简单展示游戏界面，而是将后端闭环拆解为四个可理解的证据视图。

| 视图      | 展示重点                       | 证明的问题            |
| ------- | -------------------------- | ---------------- |
| Live    | 当前对局、玩家状态、阶段推进、LLM 状态      | 系统是否可运行          |
| History | 历史对局、事件时间线、public/debug 视角 | 行为是否可追踪、可复盘      |
| Memory  | Agent 记忆、跨局经验、记忆使用情况       | Agent 是否具备长期积累能力 |
| Reports | 批量结果、胜率、fallback、治理指标      | 系统是否可评测、可治理      |

Live 视图用于证明系统能够实时推进对局，而不是只能运行离线脚本。用户可以看到当前阶段、玩家状态、发言、投票和对局进展。

History 视图用于证明系统过程可追踪。每局游戏结束后，系统可以按照事件时间线回放发言、讨论、投票、夜间行动和系统裁决，并支持从 public/debug 等不同视角检查信息边界。

Memory 视图用于证明 Agent 不是每局从零开始，而是能够积累跨局经验和对局记忆。该视图可以展示不同 Agent 的记忆内容、更新时间和使用痕迹。

Reports 视图用于证明系统具备批量评测能力。通过多局实验结果，系统可以统计胜率、存活率、行动数量、fallback 率、token 消耗和异常治理情况，使单次演示转化为可比较的实验结果。

![fig7](./fig/前端四视图证据链图.png)

### 3.4 证据链：不是页面集合，而是系统闭环

Live、History、Memory 和 Reports 并不是孤立页面，而是系统证据链的不同切面。

```text
Live     → 证明系统能运行
History  → 证明过程可追踪
Memory   → 证明经验可积累
Reports  → 证明结果可评测
Review   → 证明异常可治理
```

这条证据链的意义在于，系统不依赖一次现场演示来证明有效，而是通过持续记录、可回放数据和统计指标证明自身状态。每一次 Agent 行动都可以追溯其输入、输出、解析、校验和执行结果；每一局游戏都可以复盘其事件过程；多局对局则可以汇总为评测报告。

因此，本项目的前后端闭环体现的是一种实验系统能力：它不仅能让 LLM Agent 完成一局狼人杀，还能让研究者检查 Agent 在什么信息条件下做出行为、系统如何处理异常输出，以及最终结果是否具有可评测性。

### 3.5 五类系统能力落点

系统闭环最终落到五类能力上。

| 能力  | 具体体现                                                      |
| --- | --------------------------------------------------------- |
| 可运行 | 支持启动对局、推进阶段、调度 Agent，完成发言、讨论、投票和结算                        |
| 可追踪 | 每次 Agent 行动都有 Observation、raw output、解析结果、最终 Action 和日志记录 |
| 可复盘 | 历史对局可以按时间线回放，并支持不同可见性视角检查                                 |
| 可评测 | 批量对局可以生成胜率、行动数、fallback 率、token 等统计指标                     |
| 可治理 | fallback、非法动作、信息泄露风险和 memory 使用情况可以被记录与检查                 |

由此，系统完成了从单局运行到批量分析的升级。它的成果不是简单“能玩一局 AI 狼人杀”，而是形成了一个可运行、可追踪、可复盘、可评测、可治理的 LLM 多智能体实验闭环。

### 3.6 本章小结

本章说明了系统如何在统一 Agent Harness 之外，进一步形成完整的前后端闭环。后端负责对局执行、Agent 调度、规则裁决、事件记录、记忆更新和指标汇总；前端通过 Live、History、Memory、Reports 四个视图呈现运行证据。

通过这一闭环，系统能够证明每一步行为都有来源、每一次异常都有记录、每一局对局都可复盘、多局实验结果可以统计。因此，本项目的价值不止于实现狼人杀规则，而在于构建了一套面向 LLM 多智能体博弈的实验、复盘与评测平台。

## 四、演示框架：启动、配置与四界面使用

### 4.1 演示目标与主线

演示部分不采用“现场随机跑一局，看模型临场表现”的方式，而是采用稳定的系统 walkthrough。演示主线为：

```text
启动系统
  → 配置 Agent / LLM API
  → Live：展示运行态
  → History：展示复盘态
  → Memory：展示记忆态
  → Reports：展示评测态
```

这一章的目标是为正式展示搭建操作框架。后续可以继续补充截图、口播稿和每一步的讲解细节。

### 4.2 启动流程

演示前先确认本地环境具备以下条件：

* Python 可用；
* Node.js 和 npm 可用；
* 后端依赖已安装；
* 前端依赖已安装；
* 后端环境变量已完成必要配置。

首次运行时安装依赖：

```bash
make install
```

正式演示建议分两个终端启动。

终端一启动后端：

```bash
make backend
```

后端默认地址：

```text
http://localhost:8000
```

可以使用健康检查确认后端已经启动：

```bash
curl http://localhost:8000/api/health
```

终端二启动前端：

```bash
make frontend
```

前端默认地址：

```text
http://localhost:3000
```

如果需要手动指定后端地址，前端可使用：

```bash
REACT_APP_API_BASE_URL=http://localhost:8000
```

演示时默认使用真实后端。Mock 模式只作为开发兜底，必须显式开启：

```bash
REACT_APP_USE_MOCK=true
```

### 4.3 Agent / LLM API 配置

演示前需要先确认三类 API 配置：前端连接后端的 API Base、后端连接 LLM 的模型配置、以及开局时选择 Agent 的 Agent API。

前端默认连接本地后端：

```bash
REACT_APP_API_BASE_URL=http://localhost:8000
REACT_APP_USE_MOCK=false
```

前端会基于该地址访问 REST API，并派生 WebSocket 地址：

```text
REST:      http://localhost:8000/api/...
WebSocket: ws://localhost:8000/ws/games/{game_id}
```

演示时应确认 Mock 模式没有被静默开启。如果需要开发兜底，必须显式设置 `REACT_APP_USE_MOCK=true`，并在 UI 中展示 Mock 标记。

后端 LLM 配置分为 FakeLLM 和真实 LLM 两种。若不配置 API Key，系统进入 FakeLLM 模式。FakeLLM 适合本地流程演示，可以证明系统链路可运行，但不能作为真实模型行为能力的最终证据。

如果使用真实 LLM，需要配置后端环境变量：

```bash
ENV=development
BACKEND_PORT=8000
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

LLM_API_KEY=your_llm_api_key_here
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4-turbo
LLM_PROVIDER=openai
```

也可以使用特定模型提供商变量：

```bash
OPENAI_API_KEY=your_openai_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4-turbo

DEEPSEEK_API_KEY=your_deepseek_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

配置说明：

* API Key 不进入报告、PPT、录屏和公开仓库；
* 真实 LLM 会产生外部 API 调用、费用和本地日志；
* 答辩演示优先展示已有证据链，不依赖现场长时间批跑；
* 如需现场运行真实 LLM，应提前确认额度、网络和模型响应稳定性。

演示中会用到的主要 API 端点如下：

```text
GET /api/health
GET /api/llm/status
GET /api/agents
GET /api/agents/{agent_id}
POST /api/games
GET /api/games/{game_id}?view_mode=public
GET /api/games/{game_id}?view_mode=player&viewer_id=player_1
GET /api/games/{game_id}?view_mode=debug
GET /api/history/games
GET /api/history/games/{game_id}
GET /api/history/games/{game_id}/events?visibility=public
GET /api/history/games/{game_id}/events?visibility=debug
GET /api/history/games/{game_id}/decisions
GET /api/memory/agents
GET /api/memory/real-llm-preflight
GET /api/memory/agents/{agent_id}
GET /api/memory/agents/{agent_id}/usage
GET /api/reports
WS  /ws/games/{game_id}
```

Agent 选择通过 Agent API 完成。演示时可以先查看 Agent 库：

```bash
curl http://localhost:8000/api/agents
```

也可以查看单个 Agent 定义：

```bash
curl http://localhost:8000/api/agents/agent_linzhou_001
```

创建 9 人局时，可以显式传入 9 个 Agent：

```bash
curl -X POST http://localhost:8000/api/games \
  -H "Content-Type: application/json" \
  -d '{
    "player_count": 9,
    "agent_ids": [
      "agent_linzhou_001",
      "agent_xuran_002",
      "agent_mobei_003",
      "agent_qingyao_004",
      "agent_yanxi_005",
      "agent_shiyu_006",
      "agent_hechuan_007",
      "agent_luming_008",
      "agent_cangwu_009"
    ],
    "human_player_ids": [],
    "allow_duplicates": false,
    "role_assignment_mode": "random"
  }'
```

该接口返回 `game_id`、当前阶段、最终绑定的 `agent_ids`、玩家类型和 Agent 选择提示。这里要强调：Agent 选择是显式配置，不是前端静默 mock；如果 Agent 数量不足，系统会按规则补齐；如果 Agent 重复、数量超出或不存在，系统应给出明确反馈。

### 4.4 四个界面的使用框架

四个界面的演示顺序固定为：

```text
Live → History → Memory → Reports
```

先按以下框架搭建演示内容，后续再补充每个界面的详细讲稿。

| 界面 | 演示目的 | 操作框架 | 证明点 |
| --- | --- | --- | --- |
| Live | 展示系统实时运行态 | 创建对局、选择 Agent、切换视角、推进阶段、观察 LLM 状态 | 系统可运行，Agent 能参与完整流程 |
| History | 展示历史回放和可见性边界 | 选择历史对局、查看事件时间线、切换 public/debug、查看决策链 | 系统可追踪、可复盘，隐藏信息不会进入 public timeline |
| Memory | 展示跨局记忆和治理状态 | 查看 Agent 列表、记忆详情、memory usage、真实 LLM memory preflight | Agent 具备长期积累能力，记忆使用可审计 |
| Reports | 展示批量评测和验收证据 | 查看真实 LLM 报告、批量指标、fallback、memory audit、governance 指标 | 系统可评测、可治理，不依赖单次现场表现 |

### 4.5 Live 界面框架

Live 是演示入口，用来证明系统可以实时运行。该界面覆盖开局配置、Agent 选择、对局桌面、阶段推进、发言流、自由质询、投票统计、出局提示、LLM 调用状态和用户预测等核心流程。

```text
进入 Live
  → 查看系统状态和 LLM 状态
  → 选择或确认 Agent roster
  → 创建新对局
  → 切换 public / player / debug 视角
  → 推进夜晚、白天、发言、讨论、投票
  → 观察玩家状态、事件流、发言流和 LLM 统计
```

#### 4.5.1 Live 总览与 Agent 选择

进入 Live 后，首先展示系统总览、真实 LLM 状态、验收摘要和右侧 Agent 参赛配置区。此处用于说明：系统不是直接进入随机对局，而是先明确模型状态、验收状态和本局 Agent roster。

![Live 总览界面](./fig/Live总览界面.png)

右侧 Agent 选择区支持从预设 Agent 库中选择参赛人物。当前项目最多提供 20 个预设 Agent，每个 Agent 都带有名称、agent_id、人格标签、发言风格和策略标签。该设计用于证明：参赛者不是匿名脚本，而是可配置、可追踪、可复用的 Agent。

![人物选择界面](./fig/人物选择界面.png)

#### 4.5.2 开始游戏后的运行态

点击开始游戏后，Live 页面进入对局运行态。页面中央显示 12 人游戏桌，顶部显示当前天数、阶段、存活人数和视角模式；右侧 Workspace 提供手动推进、自动运行、速度切换和阶段动作按钮。

![开始游戏后界面](./fig/开始游戏后界面.png)

这一阶段重点说明：系统已经完成 Agent 绑定和角色分配，并进入可推进的真实游戏流程。玩家身份在 public 视角下保持隐藏，只有调试视角才会展示更多信息。

#### 4.5.3 阶段进度与实时状态

Live 页面会实时展示当前阶段和阶段完成度。夜晚行动、白天发言、自由讨论、投票、猎人开枪和裁决阶段被组织成阶段轨道，已完成节点、执行中节点和待触发节点会被区分显示。

![实时阶段状态展示](./fig/实时阶段状态展示.png)

该图用于说明：系统不仅展示最终结果，也展示游戏流程推进过程。演示时可以强调“当前阶段”“下一节点”“完成比例”和“已锁定步骤”，证明对局不是黑盒推进。

#### 4.5.4 第一天公开发言流程

进入白天后，系统会依次调度 12 位玩家完成公开发言。public 视角下只展示公开发言内容，不展示隐藏身份和私有推理。

![第一天示例发言流程](./fig/第一天示例发言流程.png)

这张图用于说明：Agent 会围绕公开信息进行发言、质疑、回应和归票倾向表达。发言流同时记录发言顺序、发言者编号、时间和公开内容。

#### 4.5.5 发言结束后的系统总结

轮流发言结束后，系统会自动生成阶段总结。总结内容会概括已发言玩家、当前争议焦点、关键证据和后续建议。

![发言结束系统总结条](./fig/发言结束系统总结条.png)

桌面中央也会同步展示当前焦点摘要，使观众在不阅读全部发言的情况下把握局势。

![发言结束桌面焦点总结](./fig/发言结束桌面焦点总结.png)

这一部分用于说明：系统不仅记录原始发言，还会将阶段信息压缩成可供后续讨论和投票参考的局势摘要。

#### 4.5.6 自由质询环节

轮流发言之后，系统进入自由质询 / 自由讨论环节。Agent 会围绕当前焦点玩家进行追问、回应和反驳。

![自由质询环节](./fig/自由质询环节.png)

该图用于说明：系统不是简单的“一轮发言后直接投票”，而是在发言和投票之间加入交互式讨论，使 Agent 能继续围绕矛盾点补充证据和压力测试。

#### 4.5.7 LLM 调用状态

自动运行过程中，界面会显示当前是否处于自动运行、当前执行节点、正在发言的玩家，以及累计 LLM 调用次数。

![LLM 调用次数提示](./fig/LLM调用次数提示.png)

这一部分用于说明：LLM 调用不是不可见的后台行为，而是会在 UI 中被显式标记，便于演示时观察模型调用次数和当前运行状态。

#### 4.5.8 投票记录与票型统计

进入投票阶段前，投票面板会显示空态统计，提示当前阶段暂无投票。

![投票记录面板](./fig/投票记录面板.png)

进入投票阶段后，投票面板会实时展示已投票数、有效票、弃票、投票率、当前领先目标、投票流向和候选人票数。

![投票流向与票数统计](./fig/投票流向与票数统计.png)

这部分用于说明：系统不仅记录“谁出局”，还记录投票过程和票型结构，为后续 History 复盘和 Reports 评测提供证据。

#### 4.5.9 出局提示与状态变化

当玩家被投票或夜晚行动淘汰后，游戏桌会显式标记出局玩家，卡片亮度降低，并显示“已出局”。顶部存活人数也会同步变化。

![玩家出局提示](./fig/玩家出局提示.png)

该图用于说明：系统能够将规则裁决结果实时反映到前端状态，观众可以直接看到存活人数、死亡玩家和当前阶段变化。

#### 4.5.10 用户预测与推理入口

Live 的 Workspace 还提供观众预测入口。用户可以锁定疑似狼人位、预测胜方、判断当晚死亡玩家，并按当前 `game_id` 保存本地预测档案。

![用户预测推理面板](./fig/用户预测推理面板.png)

该功能用于增强演示互动性：观众不只是被动观看 Agent 对局，也可以基于公开信息参与推理，并与后续真实结果对比。

本界面重点回答：系统是否真的能跑起来，Agent 是否能被调度，前端是否能实时展示运行状态，以及对局过程是否能够被用户理解和追踪。

### 4.6 History 界面框架

History 用来证明系统可以回放和审计。该界面把完成后的对局拆成历史局列表、事件时间线和 Agent 决策记录三部分，用于回答“这局发生了什么、哪些内容对 public 可见、Agent 的关键动作是否可追踪”。

![History 界面总览](./fig/History界面总览.png)

从截图可以看到，History 顶部的 Audit Desk 会汇总真实局数量、完成证据局、待归档局和当前可见边界。默认视角为 `public`，只展示公开 timeline；`private` / `debug` 信息不会进入默认视图，从界面层面证明了信息隔离规则。

左侧 Match Archive 用于选择历史对局，并展示对局状态、使用模型、开始结束时间、玩家数量、胜方、天数、事件数和 Agent 阵容。演示时可以从这里选择一局真实 LLM 完成局，说明系统不是只展示当前运行态，而是会把完成局沉淀为可复盘对象。

中间 Replay Timeline 用于按事件顺序回放公开过程。典型事件包括 `game_created`、`speech`、`vote`、`vote_result` 等。每条事件都带有天数、阶段、事件类型和可见性标签，使观众能够沿着 public 时间线理解对局如何推进。

下方 Decision Ledger 用于展示 Agent 决策记录。默认 public 视角下不暴露调试细节；切换到 debug 后，可以进一步查看 RolePolicy、Memory 注入、Fallback 修复和最终行动，从而证明 Agent 的行为不是黑箱输出，而是可以被审计和复盘。

```text
进入 History
  → 选择一局历史对局
  → 查看 public 时间线
  → 切换 debug 视角
  → 对比 public 与 debug 的信息差异
  → 查看 Agent 决策链
```

本界面重点回答：每一步行为是否可追踪，公开信息和调试信息是否分区展示，Agent 决策是否能够被复盘。

### 4.7 Memory 界面框架

Memory 用来证明 Agent 有跨局经验积累和记忆治理能力。该界面不是简单展示“记忆列表”，而是把记忆覆盖、真实 LLM 写入准备、Agent 级别档案和记忆使用痕迹放在同一审计界面中，用于说明系统是否具备长期运行与治理能力。

![Memory 界面总览](./fig/Memory界面总览.png)

从截图可以看到，Memory 顶部的 Audit Desk 展示了当前记忆治理状态：目标为每个 Agent 至少覆盖 10 局，当前 20 个 Agent 已全部达标，待补齐数量为 0，覆盖率达到 100%。右上角同时提示真实 LLM preflight 已就绪，说明系统已经完成真实 API 调用前的成本与覆盖确认。

中部的 Real LLM memory preflight 用于演示批量补齐前的安全检查。界面会展示预计真实对局数、计划最小覆盖、当前最小真实覆盖和剩余 Agent 局数，并给出可复制的 Runbook 命令。这里强调的是：真实 LLM 成本相关操作不会静默执行，而是先通过界面暴露风险和执行条件。

Real LLM Memory Coverage 区域展示 20 个 Agent 的覆盖矩阵。每个 Agent 卡片显示计划局数、差额和当前真实记忆覆盖情况，便于快速判断是否存在未达标 Agent。演示时可以说明：系统不是只对单个 Agent 做记忆，而是对整个 Agent 池进行覆盖治理。

下方 Agent Roster 与 Memory Dossier 展示单个 Agent 的记忆档案。选择某个 Agent 后，可以看到其记忆总数、真实 LLM 覆盖、最近更新时间、筛选结果数量，以及对局摘要、对手风格、自我复盘、角色经验等不同类型的记忆条目。每条记忆同时展示置信度、重要性、使用次数、创建时间和最近使用状态。

最后的 Memory Usage 时间线用于证明记忆确实被注入和检索过。界面会记录 `injected_to_prompt`、`retrieved` 等使用事件，使 Memory 不只是静态存储，而是可以被追踪到“何时被取出、何时进入 Agent 决策上下文”。

```text
进入 Memory
  → 查看 Agent memory 覆盖情况
  → 选择一个 Agent
  → 查看该 Agent 的记忆条目
  → 查看 memory usage timeline
  → 查看真实 LLM memory preflight
```

本界面重点回答：Agent 是否不是每局从零开始，记忆是否有使用痕迹，memory 写入和调用是否可审计。

### 4.8 Reports 界面框架

Reports 用来证明系统有批量评测和治理指标。该界面把真实 LLM 对局报告、标准 Demo 证据、CI 门禁、Acceptance 校验、运行指标和 Memory Truth Audit 汇总在一起，用于说明系统不是依赖单次演示印象，而是通过可量化证据判断当前版本质量。

![Reports 界面总览](./fig/Reports界面总览.png)

从截图可以看到，Reports 顶部的 Evaluation 审计区优先展示真实 LLM 报告，并明确区分 FakeLLM 报告与真实证据。界面同时给出当前 Acceptance 状态、真实报告数量、标准 Demo 数量、fallback 统计以及信息泄露复核项。这里的重点不是隐藏问题，而是把未通过项和需要复核的治理风险直接暴露出来。

CI 门禁与 Acceptance 建议区用于展示自动化评测结果。CI 分数通过时，可以证明代码质量和基础阈值达标；Acceptance 未通过时，界面会展示未满足的原因，例如真实 LLM runtime 证明缺失、API key 配置证明缺失、fail-fast 证明缺失或信息泄露检查需要复核。演示时可以强调：系统评测不是“只报喜”，而是把证据缺口作为治理对象呈现。

Baseline Report 与 Evidence Readiness 区域用于选择基准报告，并展示当前证据是否满足标准 Demo 要求。截图中可以看到真实对局数、完成证据局、待归档真实局、标准报告数量、game count、success count、max days 和 workers 等指标，这些指标用于证明报告不是手写结论，而是来自批量运行结果。

Primary Evidence Report 展示核心评测报告详情，包括模型、对局数量、最大天数、并发数、生成时间、讨论事件、LLM 调用次数、Fallback 次数、Invalid Action 次数、Memory Usage、Agent 记忆覆盖等。下方 Leaderboard Snapshot 进一步展示 Agent 级别胜率，用于观察不同 Agent 在批量对局中的表现差异。

底部 Memory Truth Audit 用于连接 Reports 与 Memory 页面。它会检查每个 Agent 的真实 LLM 记忆覆盖、Memory 引用是否来自真实 LLM 对局，以及 prompt retrieval / usage 是否真实发生。这样，Reports 不仅评测游戏结果，也评测记忆系统是否真正参与了 Agent 决策。

```text
进入 Reports
  → 查看标准真实 LLM 报告
  → 查看 game_count / success_count / failure_count
  → 查看 fallback、invalid action、token、cost 等指标
  → 查看 Memory Truth Audit
  → 查看 acceptance / governance 状态
```

本界面重点回答：系统是否有批量结果支撑，是否能暴露风险和缺口，是否用评测指标替代单次演示印象。

### 4.9 演示收束

演示最后回到系统闭环：

```text
Live 证明系统可运行
History 证明过程可追踪、可复盘
Memory 证明经验可积累、可审计
Reports 证明结果可评测、可治理
```

因此，演示结论不是“页面可以点”，而是系统已经形成从对局执行、Agent 调度、记忆更新、历史回放到批量评测的完整证据链。

## 五、边界、缺陷与后续收口

### 5.1 为什么需要主动说明边界

本项目已经形成了较完整的工程闭环：后端可以驱动对局、调度 Agent、记录事件、写入 Memory、生成 Review 与 Reports；前端可以通过 Live、History、Memory、Reports 四个界面展示运行态、复盘态、记忆态和评测态。CI 门禁与基础构建也说明系统具备可运行、可验证的工程基础。

但这并不等同于“所有真实 LLM 证据已经完全闭合”。因此，第五章不把风险放在附录，而是主动说明当前系统的边界：哪些能力已经可演示，哪些能力已经有证据，哪些能力还需要继续收口。

### 5.2 当前已经完成的部分

当前系统已经完成的是“可运行的多智能体狼人杀实验平台”，而不是单纯的页面 Demo。

```text
可运行：Live 可以启动真实对局并实时推进
可追踪：History 可以回放 public 时间线与 debug 决策链
可复盘：Review 与 Decision Ledger 可以追踪 Agent 行为
可评测：Reports 可以展示批量指标、成本、fallback 与胜率
可治理：Memory、visibility、fallback、acceptance 都有显式看板
```

这部分说明项目的基础工程质量已经形成闭环。即使 Acceptance 没有完全通过，系统也不是停留在“能跑一次”的状态，而是已经具备发现问题、暴露问题和继续修复问题的机制。

### 5.3 当前仍存在的主要缺陷

第一，真实 LLM 长批量运行证据还需要继续补强。当前已经有真实 LLM 批量报告，例如 17 局真实 LLM 对局、1890 次 LLM 调用、约 389 万 token、fallback 率约 0.79%。这些数据证明系统已经跑过真实模型，但从严格验收角度看，仍需要更长周期、更稳定配置、更多批次的真实 LLM 运行来证明结果稳定性。

第二，CI 通过和 Acceptance 通过不能混为一谈。CI 主要证明代码构建、测试和基础质量门槛达标；Acceptance 更强调真实证据是否完整，包括真实 LLM runtime 证明、API key 配置证明、fail-fast 证明、真实报告 artifact 和信息隔离检查。当前 Reports 中已经明确区分这两类状态，这是系统治理能力的体现，但也说明 Acceptance 仍有后续收口空间。

第三，信息泄露样本需要进一步复核。Reports 中已经暴露 private info leak 需要复核的样本数量，说明系统没有回避风险。这里的问题不一定代表前端 public 视图一定泄露了角色信息，但说明自动审计发现了可疑样本，需要继续追踪来源：是事件 visibility 标注不准确、debug 数据进入了报告、还是某些 Agent 发言中推断性表达被误判为泄露。

第四，runtime artifact 仍需要更强的自证明能力。当前系统可以展示模型名、真实 LLM 标记、调用次数、token、成本和报告文件，但严格验收还需要把“运行时确实使用真实模型”的证据链做得更硬，例如记录脱敏后的 provider、endpoint、request id、运行配置 hash、环境检查结果和 fail-fast 状态，避免报告文件只能证明结果，不能充分证明运行环境。

第五，Agent 行为质量仍有提升空间。真实 LLM 批量报告中仍存在 fallback 与 invalid action，说明 LLM 输出治理漏斗是必要的，但也说明 prompt、动作 schema、规则约束和修复策略还没有达到完全稳定。后续需要继续降低 invalid action，区分解析失败、非法目标、阶段不匹配、角色权限错误等根因，而不是只统计总数。

第六，胜负结果存在样本偏置风险。当前示例报告中狼人胜率明显偏高，这既可能来自样本规模不足，也可能来自规则节奏、角色行动策略、发言策略或投票策略偏置。现阶段不能把单批次胜率直接解释为 Agent 能力强弱，需要更多种子、多模型、多角色配置和更大样本量进行对照。

第七，Memory 已证明“被写入和被使用”，但还需要证明“使用后有效”。Memory 页面已经可以展示覆盖矩阵、Memory Dossier 和 usage timeline，说明记忆不是静态文件；但更进一步的评测应该比较开启 Memory 与关闭 Memory 的差异，例如胜率变化、发言一致性、策略稳定性、重复错误减少情况。

### 5.4 后续重点收口方向

后续工作应优先围绕真实证据链收口，而不是继续堆叠新功能。

| 收口方向 | 当前状态 | 后续目标 |
|---|---|---|
| 真实 LLM 长批量运行 | 已有真实 LLM 批量报告 | 增加批次数、种子数和模型对照，形成稳定统计结论 |
| Acceptance 真实证据 | 已区分 CI 与 Acceptance | 补齐 runtime artifact、API 配置证明和 fail-fast 证明 |
| 信息隔离审计 | 已暴露疑似泄露样本 | 对样本逐条复核，明确误报、prompt 泄露或事件标注问题 |
| 行为治理 | 已记录 fallback / invalid action | 降低非法动作比例，并按根因分类治理 |
| Memory 有效性 | 已证明覆盖和使用 | 增加 A/B 实验，证明 Memory 对策略质量的实际收益 |
| 评测代表性 | 已有 Reports 指标 | 扩展到多模型、多配置、多轮次统计 |

### 5.5 本章小结

本项目当前最重要的结论不是“系统没有风险”，而是“系统已经能把风险显式暴露出来”。工程质量已经形成闭环；真实 LLM 长批量运行、信息泄露样本复核和 runtime artifact 自证明，是后续最重要的收口项。
