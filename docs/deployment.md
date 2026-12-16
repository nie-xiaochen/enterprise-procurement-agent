# 部署与使用

## 1. 安装依赖

建议在 Ubuntu / AutoDL 上使用 Python 3.12、PostgreSQL 14、Node.js 24 和 uv（锁文件对应 uv 0.13.10）。

```bash
uv sync --frozen --python 3.12
cp .env.example .env
cp .env.business.example .env.business
cp .env.purchase_ai.example .env.purchase_ai
```

## 2. 配置

| 文件 | 配置项 | 用途 |
| --- | --- | --- |
| `.env` | `HOST=127.0.0.1`、`PORT=8080`、`DATABASE_TYPE=sqlite` | 通用服务与监听地址 |
| `.env` | `USE_FAKE_MODEL=true` | 通用 Agent 的本地演示模型，不影响采购 GLM 分析 |
| `.env.business` | `PURCHASE_DATABASE_URL` | 采购业务 PostgreSQL DSN |
| `.env.purchase_ai` | `AUTODL_API_KEY`、`AUTODL_BASE_URL`、`AUTODL_MODEL` | GLM-5 兼容 API |
| `.env.purchase_roles` | `EMPLOYEE_TOKEN`、`MANAGER_TOKEN`、`ADMIN_TOKEN` | 三个演示角色的登录凭据 |

例如，在 `.env.business` 中填入专用开发数据库的连接字符串：

```dotenv
PURCHASE_DATABASE_URL=postgresql://YOUR_USER:YOUR_PASSWORD@127.0.0.1:5432/YOUR_DATABASE
```

真实 API Key、数据库密码及角色 Token 仅保存在本地配置文件或环境变量中。已配置的同名环境变量优先于文件。需要启用其他通用 Agent 模型时，可在 `.env` 中配置对应模型供应商，并关闭 `USE_FAKE_MODEL`。

## 3. 数据库迁移与账号初始化

先创建专用开发数据库及账号，并保证账号具备创建表、索引和触发器的权限。使用 `psql` 连接数据库（根据本地环境调整主机、用户名及数据库名）：

```bash
psql -h 127.0.0.1 -U YOUR_USER -d YOUR_DATABASE -v ON_ERROR_STOP=1 \
  -f migrations/001_business.sql \
  -f migrations/002_rbac.sql \
  -f migrations/003_reliability.sql
```

初始化演示角色：

```bash
uv run --frozen --python 3.12 python scripts/init_demo_users.py
```

如果 `.env.purchase_roles` 不存在，脚本会创建随机 Token 并将哈希写入数据库；如果已经存在，会使用其中的有效 Token，不覆盖文件或恢复已撤销凭据。登录时从本地文件读取对应角色的 Token；如果使用同名环境变量覆盖，则使用实际生效的 Token。

## 4. 启动

后端：

```bash
uv run --frozen --python 3.12 python src/run_service.py
curl http://127.0.0.1:8080/health
```

恢复 Worker（独立终端）：

```bash
uv run --frozen --python 3.12 python scripts/purchase_recovery_worker.py
```

前端（独立终端）：

```bash
cd frontend
npm ci
npm run dev
```

浏览器打开 `http://127.0.0.1:5173`。Vite 将 `/api` 与 `/health` 请求转发到 FastAPI 的 8080 端口。远程开发可使用 SSH 端口转发访问本机监听服务。

## 5. 采购业务接口

以下接口均位于 `/api/v1/purchases` 下，使用 `Authorization: Bearer <TOKEN>` 认证。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/me` | 当前角色与身份 |
| POST | `/` | 员工创建采购 |
| GET | `/` | 查询采购任务 |
| GET | `/{task_id}` | 任务详情 |
| POST | `/{task_id}/review` | 经理批准或拒绝 |
| POST | `/{task_id}/analyze` | AI 辅助分析 |
| POST | `/{task_id}/recover` | 管理员恢复任务 |
| GET | `/{task_id}/audit` | 审计记录 |

金额以整数分表示。FastAPI OpenAPI 文档位于 `http://127.0.0.1:8080/docs`。

## 6. 测试

```bash
uv run --frozen --python 3.12 pytest -q
```

启动采购 API 和专用测试数据库、初始化演示角色后，运行采购集成测试：

```bash
bash scripts/test_purchase_suite.sh
```

该命令显式启用 `--run-purchase-live`，会创建演示采购记录。GLM Tool Calling 检查会发起真实模型 API 请求：

```bash
uv run --frozen --python 3.12 python scripts/test_purchase_ai_agent.py
```

前端构建：

```bash
cd frontend
npm ci
npm run build
```

## 7. 部署边界

采购单为模拟业务结果。演示角色 Token 不提供完整的企业 SSO 和任务级数据隔离，服务应限制在受信任的开发环境中；面向真实业务部署时需实施 HTTPS、身份认证、对象级授权与运维监控。

保留的通用 Agent、Streamlit 和 Docker 配置用于原框架的扩展场景，并非采购 React 工作台的完整容器部署方案。通用 AG-UI 接口参考 [AG-UI 文档](AGUI.md)。
