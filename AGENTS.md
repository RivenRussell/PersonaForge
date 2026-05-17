# PersonaForge AGENTS.md

本文件是 PersonaForge 项目内所有 coding agent 的执行准则。它的目标不是描述愿景，而是让后续代码编写稳定地服务当前 V2 版本：多人物画像、异步大聊天记录导入、人物隔离知识库、知识编译器、知识图谱浏览、混合增强对话和完整上线门禁。

若本文件、用户最新指令、本地计划书和现有代码之间发生冲突，优先级如下：

1. 用户最新明确指令。
2. 隐私、安全、授权和不破坏数据的要求。
3. 本文件。
4. 当前执行计划书。
5. 现有代码习惯。

如果冲突会改变产品范围、削弱隐私安全、影响删除闭环、引入真实云端费用、改变数据库迁移路线或存在多种合理解释，必须暂停向用户确认。

## 当前执行计划

当前唯一保留并优先执行的计划书是：

`docs/superpowers/plans/2026-05-14-personaforge-v2-knowledge-compiler-plan.md`

执行任何开发任务前必须先读取该计划书的相关 Task、依赖 Task 和验收命令。计划书已经经过五轮“检查计划 -> 发现问题 -> 修改计划”硬化，默认按它执行。

重要执行约束：

- 必须从 Task 0 开始恢复 V2-only 测试和发布门禁。
- 不要恢复旧 MVP 测试、旧 MVP E2E、旧 MVP release 计划或旧 smoke 脚本。
- 后续每个 Task 按 TDD 执行：先写失败测试，再实现最小通过代码，再运行目标测试和相关聚合检查。
- 计划书中的文件路径、API 契约、测试 helper、最终门禁是 canonical source。若实现中发现偏差，优先修正实现；若计划确实有缺陷，在最终汇报中说明采用的最小修正。

## 项目定位

PersonaForge 是本地优先、授权前提下的人物对话系统。它不微调、不蒸馏、不训练模型，而是从已授权的人物聊天记录和资料中构建可追溯的知识层、风格层和检索上下文，再通过 OpenAI-compatible API 生成对话。

聊天记录提取与 PersonaForge 分离。外部工具负责导出微信聊天记录，例如 `wx-cli --format json`。PersonaForge 只接收导出后的结构化数据，负责清洗、建库、画像管理、知识编译、风格样例、检索和 Web 聊天体验。

目标人物必须明确授权。系统必须支持授权记录、来源追踪、数据删除闭环，以及“这是 AI 模拟”的边界提示。

## V2 产品目标

V2 不再是单目标人物 MVP。当前版本必须支持：

- 多人物画像管理。
- 根据聊天记录名称、发送者和用户选择归并到稳定 `persona_id`。
- 每个知识来源在添加时必须绑定人物。
- 知识库管理界面默认按人物隔离。
- 私有知识不得跨人物出现在管理页、图谱、检索、聊天 payload 或日志。
- 共享知识仍归属于创建人物，默认不出现在其他人物管理页；只有聊天选择 `personal_shared` 范围时才参与检索。
- 异步大聊天记录导入，8 万条级别导入不得卡死前端。
- LLM-wiki-inspired 知识编译管线：source -> claim -> review -> entity/relation -> graph/retrieval。
- Cytoscape.js 前端图谱浏览；SQLite 仍是事实源，不引入 Neo4j 或独立图数据库。
- 混合增强方法，包括样例召回、上下文样式、候选重排、两阶段生成和 baseline fallback。
- 全中文主要 UI。
- 上线前完整测试门禁。

## 非目标和边界

不得实现以下内容，除非用户后续明确改变路线：

- 不内置微信数据库解密、进程扫描、密钥提取或绕过授权的数据获取。
- 不做 fine-tune、LoRA、模型蒸馏或训练链路。
- 不直接集成外部 LLM-wiki CLI，不复制或移植 LLM-wiki 源码模块，只借鉴架构思想。
- 不把聊天记录自动编译成事实知识。聊天导入默认只用于风格样例；只有用户在知识库中明确选择某个导入任务并编译时，才可成为知识来源。
- 不引入 Neo4j 或独立图数据库。
- 不做多用户权限、云同步或公开部署。
- 不让语音、图片、表情、文件等多模态内容参与生成，除非后续明确扩展。
- 不优先生成 Codex/Claude skill。

## 技术栈

- 后端：Python 3.12 + FastAPI + SQLite + Pydantic。
- 前端：React + Vite + TypeScript。
- 前端测试：Vitest + Testing Library。
- E2E：Playwright。
- 图谱可视化：Cytoscape.js，只在前端使用。
- 模型接口：OpenAI-compatible API。
- 本地 provider：Ollama、LM Studio、vLLM 等兼容服务。
- 云端 provider：OpenAI、DeepSeek 或其他兼容服务。

Python 环境必须与系统 Python 和 base 环境隔离，优先使用 Conda/Miniconda 项目环境 `personaforge`。所有 Python 依赖安装在项目专用环境内。

云端 API 是产品能力之一，但所有云端调用必须显式提示隐私影响，且测试必须使用 mock 或本地 fake，避免泄露密钥或产生不可控费用。

## Canonical V2 契约

### 人物和作用域

- 所有 V2 中读、写、编译、删除、检索或聊天的 persona-bound 数据都必须显式携带 `persona_id`。
- Legacy route 可以保留兼容，但当数据库中存在多个 persona 且请求没有 `persona_id` 时，必须返回 HTTP 409，不得默认选择第一个人物。
- 严禁使用 `select id from persona order by created_at limit 1` 执行有副作用操作，除非它在明确的单人物兼容 helper 中并且有多人物保护。
- `persona.label` 是稳定管理标签；`display_name` 是展示名；alias 只用于识别和归并，不作为权限边界。

### 知识库和图谱

- 新知识接口使用 `/api/knowledge/*`。
- 旧 `/api/wiki/*` 可以作为兼容 wrapper 保留，但 V2 前端必须调用 `/api/knowledge/*`。
- `source_kind` 是 V2 API 字段；`wiki_source.source_type` 是 legacy 存储字段。服务层必须明确映射，不要让前后端各自猜。
- `visibility` 只有 `private` 和 `shared`。
- 确定事实必须有来源引用。无来源内容不得进入 confirmed 知识层。
- graph 是 SQLite 中 claim/entity/relation 的派生视图，不是新的事实源。
- 图谱编辑在 V2 只做轻量审核动作，例如确认、驳回、标记冲突；不要做复杂拖拽建边编辑器。

### 导入

导入标准消息字段：

- `source`
- `conversation_id`
- `message_id`
- `timestamp`
- `sender_id`
- `sender_name`
- `is_target`
- `chat_type`
- `content`
- `message_type`
- `raw`，SQLite 中对应 `raw_json`

导入流程必须包括 JSON 解析、发送者统计、目标人物选择、文本消息过滤、去重、时间规范化、原始字段保留和 JSONL 调试导出。

大文件导入必须走异步 job：

- 前端 file-first，粘贴 JSON 只用于小样本和调试。
- 后端受控 staging 目录，不允许路径穿越。
- job 必须有状态、进度、错误摘要和预览结果。
- 前端轮询进度并展示中文状态，不得一次性把 8 万条消息渲染进 UI。

### 对话生成

对话链路：

1. 接收用户消息和 `persona_id`。
2. 按 `knowledge_scope` 检索 persona 知识。
3. 检索 persona-specific 风格样例。
4. 组装 provider-free prompt/context 边界。
5. 可选执行混合增强：候选重排、事实约束草稿、风格改写。
6. 调用 OpenAI-compatible chat model。
7. 返回回答、引用和安全的 provider metadata。

模型不得在无来源支撑时编造确定事实。回答默认可以不展开来源，但 UI 必须提供可展开来源面板。

## 安全与隐私

数据默认本地存储。任何上传、导入和 API 参数都必须校验，防止路径穿越、超大文件、坏 JSON、恶意文件名和异常字段。

日志默认不得记录：

- 完整聊天原文。
- 完整授权资料原文。
- 完整 prompt。
- API key。
- 本地绝对路径。
- 其他人物的私有知识。

使用云端 provider 前必须明确提示：检索片段、用户问题和必要上下文会发送给第三方模型服务。云端 provider 不是兜底能力；它与本地 provider 同样是一等能力，但必须接受隐私约束。

删除人物数据必须覆盖至少：

- `persona_alias`
- `wiki_relation`
- `wiki_entity`
- `wiki_claim`
- `wiki_entry_source`
- `wiki_entry`
- `wiki_source`
- `style_example`
- `style_profile`
- `vector_index_item`
- `message`
- `import_job`
- `authorization`
- `chat_session`
- `chat_message`
- `persona`

删除指定人物不得删除其他人物。删除响应必须包含相关表的 count，即使为 0。

## 测试和上线门禁

当前仓库旧测试已被清理。必须按 V2 计划 Task 0 重建测试基线，然后再执行后续任务。

所有后端 API、集成、安全、性能测试必须使用 Task 0 创建的 `tests.helpers.create_test_client()`，该 helper 必须使用内存 SQLite。不得在测试中直接 `TestClient(create_app())`，因为这可能打开 `data/personaforge.sqlite3` 并污染真实本地数据。

前端组件测试使用 Vitest + Testing Library。E2E 使用 Playwright。云端 provider 测试必须 mock，不得依赖真实云端凭据。

行为性变更必须遵循最小 TDD 闭环：

1. 写或更新失败测试。
2. 运行目标测试，确认失败原因有意义。
3. 写最小实现。
4. 再次运行目标测试。
5. 运行相关聚合检查，例如后端 pytest、前端 typecheck/build、E2E、安全或性能测试。
6. 没有最新命令输出，不得声称通过。

最终上线门禁以计划书为准，至少包括：

```powershell
python -m pytest -v
python -m pytest tests/security -v
python -m pytest tests/performance -v -m performance
cd frontend
npm run test
npm run typecheck
npm run build
npm run e2e
```

人工验收至少确认：

- 左侧导航只有 `聊天`、`人物画像管理`、`知识库管理`、`设置`。
- 所有主要 UI 文案为中文。
- 可创建至少两个画像。
- 不同画像聊天记录互不混淆。
- 8 万聊天记录导入不导致页面卡死。
- 知识库管理默认按人物隔离。
- 添加知识必须绑定人物。
- 私有知识不会跨人物出现在管理页、图谱、检索、聊天 payload。
- 共享知识只在聊天选择 `个人 + 共享知识库` 时参与。
- 图谱能浏览节点、边、来源和冲突。
- 混合增强可关闭并回退 baseline。
- 云端 provider 不接收完整聊天记录。
- 删除指定人物不会删除其他人物。

## 执行流程

### 任务级预检

执行每个 Task 前必须：

1. 阅读计划书中当前 Task、依赖 Task、文件清单和验收命令。
2. 对照现有代码检查缺失文件、未定义类型、前后端契约不一致、测试 fake 形状不匹配、依赖缺失、命令不可运行、验证门禁冲突和安全遗漏。
3. 若问题很小且正确行为可从本文件、现有代码或计划推出，采用最小修正继续执行，并在最终汇报记录。
4. 若问题会改变范围、安全、删除闭环、真实云端费用、schema/migration 或架构路线，暂停确认。

不得盲目执行无法编译、无法运行、与计划契约冲突或违反本文件的步骤。

### 变更原则

- 保持简单，不做超出当前 Task 的抽象。
- 每一行改动都必须能追溯到当前 Task 或必要修正。
- 不重构无关代码。
- 不删除用户或其他 agent 的无关改动。
- 不引入训练链路。
- 不为单次使用创建复杂框架。
- 对结构化数据使用结构化 parser 或 schema，不做脆弱字符串拼接。
- SQLite migration 必须 additive：已有表新增列必须 nullable 或有确定默认值；先回填再建唯一索引。
- 共享契约、数据库 schema、依赖配置、API 入口、路由入口、删除闭环和发布门禁不得由多个实现型 subagent 并行修改。

### 契约一致性检查

涉及 API、数据库、schema、前端类型或测试 fake 数据时，必须同步核对：

- SQLite 表和字段。
- 后端 service 返回值。
- API route 请求和响应。
- Pydantic schema。
- 前端 TypeScript 类型。
- 前端组件测试中的 fake API。
- E2E fixture 或 mock。
- 计划书中的验收描述。

如果形状不同，必须统一，或明确写出映射边界，例如 `StandardMessage.raw` 对应 SQLite `message.raw_json`。

### Subagent 使用

默认采用均衡模式：

- 小范围、强耦合、容易直接验证的任务由当前 agent 直接实现。
- 相互独立、写入范围清晰、需要并行审查的任务可用 subagent。
- 同时运行的 subagent 不得超过 10。

优先把 subagent 用于：

- 独立后端服务。
- 独立前端页面或组件。
- 独立测试文件。
- 计划一致性审查。
- API 契约审查。
- 隐私安全审查。
- 删除闭环审查。
- 性能或发布前检查。

派发 subagent 时必须明确：

- 负责文件或模块范围。
- 对应计划片段和验收标准。
- 必须运行或建议运行的测试命令。
- 不得回滚用户或其他 agent 的无关改动。
- 返回结果必须包含改动文件、测试结果、未解决风险和关键假设。

不要让多个实现型 subagent 同时修改同一 schema、同一 package 配置、同一路由入口、同一共享类型或同一删除闭环。

## 文档规则

文档也要服务执行，不写漂亮但不可落地的说明。

- 当前计划书是 V2 的 canonical source，不要再新增平行的大计划。
- 修改计划或文档时，不保留 `TBD`、`TODO`、`implement later`、`fill in details`、`Similar to Task` 等占位写法。
- 所有被引用的类型、函数、文件、命令、返回值和验证方式都必须有定义。
- 对 `tsconfig`、Vite、Vitest、Playwright、数据库迁移、发布门禁等共享配置，只保留一个 canonical source，其他文档引用它。
- 如果发现计划书和实现之间存在偏差，优先按计划契约修正实现；若计划有明显错误，在最终汇报中记录采用的修正。

## 自动化和暂停边界

默认尽可能自动推进，直到当前任务完成、验证并汇报。但遇到以下情况必须暂停确认：

- 需求范围不明确且存在多个合理实现方向。
- 可能删除或覆盖用户数据。
- 可能泄露聊天记录、授权资料、API key、完整 prompt 或本地绝对路径。
- 需要真实云端 provider 凭据或可能产生费用。
- 需要执行破坏性 git 或文件系统操作。
- 本文件、计划书和用户最新指令之间存在无法自行消解的冲突。

## 最终汇报要求

每轮实现完成后，最终汇报必须包含：

- 完成了哪个计划 Task 或哪部分。
- 修改的关键文件。
- 运行过的验证命令和结果。
- 发现过的计划问题及采用的最小修正。
- 未解决风险或下一步建议。

未运行过验证命令，不得声称测试、构建、E2E、安全或性能通过。
