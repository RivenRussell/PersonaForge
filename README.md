# PersonaForge

PersonaForge 是一个本地优先、授权前提下的人物对话项目。

它的目标不是微调模型，而是把已授权的人物聊天记录和资料整理成可追溯的知识库、风格画像和检索上下文，再通过 OpenAI-compatible 接口驱动聊天。

## 项目特性

- 支持 `wx-cli` 导出的 JSON 聊天记录导入
- 支持选择目标人物并保留原始来源
- 支持 Markdown、TXT、PDF 和手写资料导入
- 支持人物 Wiki、风格画像、样例召回和引用展示
- 支持本地或云端 OpenAI-compatible 模型
- 支持聊天会话、来源展开、数据删除闭环
- 默认本地存储，适合单用户本地使用

## 技术栈

- 后端：Python 3.12 + FastAPI + SQLite
- 前端：React + Vite + TypeScript
- 向量检索：本地向量库/本地检索实现
- 模型接口：OpenAI-compatible API

## 仓库内容

本仓库包含可公开发布的源码、测试和文档：

- `backend/personaforge/**`
- `frontend/src/**`
- `tests/**`
- `docs/**`
- `scripts/**`
- `environment.yml`
- `pyproject.toml`
- `start-personaforge.bat`
- `README.md`

以下内容保留在本地，不上传到 GitHub：

- `data/`
- `*.sqlite*`, `*.db`, `*.jsonl`, `*.log`
- `frontend/node_modules/`
- `frontend/dist/`
- `frontend/.tmp/`
- `frontend/.vite-cache/`
- `frontend/test-results/`
- `frontend/playwright-report/`
- `docs/release/real-data-acceptance.md`
- `scripts/real-data-smoke.ps1`

## 环境准备

### 方式一：Conda

```powershell
conda env create -f environment.yml
conda activate personaforge
```

### 方式二：更新已有环境

```powershell
conda env update -f environment.yml --prune
conda activate personaforge
```

### 前端依赖

```powershell
cd frontend
npm install
```

## 启动项目

### 后端

```powershell
uvicorn personaforge.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

### 前端

```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

浏览器打开：

- 前端：`http://127.0.0.1:5173`
- 后端健康检查：`http://127.0.0.1:8000/health`
- FastAPI 文档：`http://127.0.0.1:8000/docs`

### Windows 一键启动

双击 `start-personaforge.bat` 即可同时启动后端和前端。

## 数据存储

默认数据库路径是：

```text
data/personaforge.sqlite3
```

你也可以通过环境变量自定义：

```powershell
$env:PERSONAFORGE_DATABASE_PATH = "D:\path\to\personaforge.sqlite3"
```

## Provider 配置

PersonaForge 使用 OpenAI-compatible 接口配置模型。

在 Provider 页面中可以分别设置：

- Chat Provider
- Embedding Provider
- `base_url`
- `api_key`
- `chat_model`
- `embedding_model`
- 超时时间

云端 provider 需要显式确认隐私提示，因为检索片段和必要上下文会发送到第三方模型服务。

推荐使用方式：

- 本地模型：填本地兼容服务地址，例如 Ollama、LM Studio、vLLM
- 云端聊天：可选 DeepSeek 等兼容服务
- 云端 embedding：可选硅基流动等兼容服务

## 导入流程

1. 准备 `wx-cli` 导出的 JSON
2. 打开 Import 页面
3. 粘贴 JSON 或上传 `.json` 文件
4. 点击 Preview 查看发送者统计
5. 选择目标人物
6. 填写人物显示名和授权说明
7. 点击 Commit 提交
8. 通过 JSONL 链接导出调试结果

提示：

- 只支持文本消息进入后续风格和检索链路
- 原始字段会保留，便于溯源
- 导入前会做去重和规范化

## Wiki

Wiki 页面用于沉淀人物知识。

支持：

- 手动录入
- Markdown 文件
- TXT 文件
- PDF 文件

Wiki 数据会分为：

- Confirmed
- Pending
- Conflict

并且支持：

- 来源列表查看
- 条目状态切换
- 条目删除
- 来源删除
- 引用展开

## Style

Style 页面会从目标人物的文本消息中生成风格画像，包含：

- 常用表达
- 口头禅
- 回复长度
- 标点习惯
- 情绪表达
- 拒绝方式
- 场景化回复习惯

它不是训练出来的模型，而是基于统计和样例检索的轻量风格层。

## Chat

聊天时，系统会：

1. 接收用户消息
2. 检索 Wiki 事实
3. 检索风格样例
4. 组装系统提示词
5. 调用 OpenAI-compatible chat model
6. 返回回答和来源引用

页面中可以：

- 查看 retrieval 状态
- 重建 retrieval index
- 调整上下文模式
- 调整最近消息和检索片段数量
- 展开来源面板

## Delete

Delete 页面提供人物数据删除闭环，覆盖：

- 导入记录
- 标准化消息
- Wiki 资料
- 风格画像
- 向量索引
- 聊天会话
- 授权记录

删除操作需要输入 `DELETE` 才会启用。

## 测试

后端测试：

```powershell
python -m pytest -v
python -m pytest tests/security -v
python -m pytest tests/performance -v -m performance
```

前端测试：

```powershell
cd frontend
npm run test
npm run typecheck
npm run build
npm run e2e
```

Windows 下也可以直接运行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

## 安全与隐私

- 数据默认只保存在本地
- 云端 provider 必须显式确认隐私提示
- API key 不应写入源码、日志或提交记录
- 完整聊天原文、完整 prompt 和本地绝对路径不应出现在公开输出里
- 删除操作应覆盖全部人物关联数据

## 开发说明

这个项目采用“本地优先 + 授权前提 + 可追溯来源”的原则。

如果你只是想先跑起来，最短路径是：

1. 创建 Conda 环境
2. 安装前端依赖
3. 启动后端
4. 启动前端
5. 在 Provider 页面配置模型
6. 导入授权聊天记录
7. 构建 Wiki 和 Style
8. 开始聊天

## 许可证

当前仓库尚未单独写明许可证文件；如需公开发布，请先补充合适的开源许可证。
