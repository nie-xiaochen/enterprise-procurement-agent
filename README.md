# Enterprise Procurement Agent

基于 LangGraph、GLM-5、FastAPI、PostgreSQL 和 React 的企业采购审批与 AI 辅助分析系统，覆盖采购申请、规则校验、人工审批、采购历史查询、故障恢复和操作审计。

## 核心功能

- **采购审批**：通过 LangGraph Interrupt / Command Resume 实现人工审批和工作流恢复。
- **AI 辅助分析**：GLM-5 通过 Tool Calling 查询采购规则和历史记录，生成审核参考报告。
- **业务持久化**：PostgreSQL 保存任务、审批记录、执行账本与审计日志，SQLite 保存工作流 Checkpoint。
- **故障恢复**：Recovery Worker 消费恢复队列，借助幂等账本避免重复执行模拟采购。
- **角色权限**：员工、经理、管理员使用独立 Token 登录与操作。
- **管理工作台**：React + Ant Design 提供采购任务、审批中心、AI 分析及审计页面。

## 采购规则

| 单笔采购金额 | 处理方式 |
| --- | --- |
| 0 < 金额 ≤ 500 元 | 自动审批 |
| 500 元 < 金额 ≤ 10,000 元 | 经理人工审批 |
| 金额 > 10,000 元 | 规则拒绝 |

AI 负责提供审核参考，不代替业务规则和人工决策。采购执行生成模拟采购单，不对接真实 ERP 或支付系统。

## 系统架构

```mermaid
flowchart TD
    UI[React / Ant Design] --> API[FastAPI]
    API --> WF[LangGraph 审批工作流]
    API --> AI[GLM-5 Agent]
    WF --> CP[(SQLite Checkpoint)]
    WF --> RULE[采购规则]
    WF --> DB[(PostgreSQL)]
    AI --> TOOL[Tool Calling]
    TOOL --> RULE
    TOOL --> DB
    DB --> WORKER[Recovery Worker]
    WORKER --> API
```

## 界面展示

![采购任务工作台](docs/screenshots/dashboard.png)

[人工审批](docs/screenshots/approval.png) · [AI 采购分析](docs/screenshots/ai-analysis.png) · [操作审计](docs/screenshots/audit.png)

## 快速开始

环境：Python 3.12、uv、PostgreSQL 14、Node.js 24、可用的 GLM-5 兼容 API。

```bash
uv sync --frozen --python 3.12
cp .env.example .env
cp .env.business.example .env.business
cp .env.purchase_ai.example .env.purchase_ai
```

按照 [部署文档](docs/deployment.md) 配置数据库、执行迁移并初始化演示账号。启动后端：

```bash
uv run --frozen --python 3.12 python src/run_service.py
```

在独立终端启动恢复 Worker 和前端：

```bash
uv run --frozen --python 3.12 python scripts/purchase_recovery_worker.py
```

```bash
cd frontend
npm ci
npm run dev
```

访问 `http://127.0.0.1:5173`，使用 `.env.purchase_roles` 中对应角色的 Token 登录。

## 项目结构

```text
enterprise-procurement-agent/
├── frontend/              # React 管理工作台
├── src/
│   ├── agents/            # LangGraph 工作流与 AI 工具
│   ├── service/           # FastAPI、认证、持久化与恢复
│   ├── core/              # 模型与通用服务配置
│   ├── memory/            # 通用 Agent Checkpoint
│   ├── purchase_config.py # 采购配置
│   └── purchase_policy.py # 统一采购规则
├── migrations/            # PostgreSQL 数据库迁移
├── scripts/               # 初始化、恢复及辅助工具
├── tests/                 # 单元测试与集成测试
├── docs/                  # 部署文档与界面截图
├── pyproject.toml
└── uv.lock
```

## 测试

```bash
uv run --frozen --python 3.12 pytest -q
```

采购 API 与数据库集成测试需要启动服务后执行 `bash scripts/test_purchase_suite.sh`。

## 开源许可

本项目基于 [agent-service-toolkit](https://github.com/JoshuaC215/agent-service-toolkit) 扩展开发，采用 [MIT License](LICENSE)。通用 Agent 接口与可选模型配置可参考上游项目文档。
