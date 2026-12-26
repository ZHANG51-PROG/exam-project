# 录音转写与智能摘要服务

一个简化版的「录音转写与智能摘要」后端服务：客户端上传音频，服务端异步完成 Mock 转写与真实 LLM 摘要，客户端可查询任务状态、录音详情，并支持失败重试与删除。

## 功能

- `POST /v1/recordings`：上传录音，立即返回 `recording_id / task_id / status`
- 异步流水线：`pending -> transcribing -> summarizing -> done`，任一阶段失败进入 `failed`
- Mock 转写：随机耗时 5~15 秒，约 20% 概率失败
- DeepSeek 摘要：输出 `summary / key_points / todos`
- 失败自动重试：最多 3 次，指数退避（2s、4s、8s）
- 流式摘要：SSE 实时返回摘要生成过程
- 查询、重试、删除接口

## 技术栈

- Python 3.12+ / FastAPI / Uvicorn
- SQLAlchemy 2.0（异步）+ MySQL 8
- Alembic 数据库迁移
- `asyncio.Queue` 后台任务 + 3 个并发 worker
- DeepSeek OpenAI 兼容接口（`httpx`）
- Pytest + pytest-asyncio

## 架构

```mermaid
flowchart LR
    Client[客户端] -->|上传/查询| API[FastAPI]
    API --> DB[(MySQL)]
    API --> Disk[(storage/recordings)]
    API --> Queue[asyncio.Queue]
    Queue --> Worker[3 x worker]
    Worker -->|Mock 转写| Transcribing[transcribing]
    Worker -->|DeepSeek| Summarizing[summarizing]
    Summarizing --> Done[done]
```

## 目录结构

```text
app/
  api/            # 路由层
  services/       # 转写、摘要、LLM
  config.py       # 配置
  db.py           # 数据库连接
  models.py       # ORM 模型
  schemas.py      # Pydantic 模型
alembic/          # 迁移脚本
tests/            # 测试
main.py           # 入口
api.http          # API 调试文件
```

## 快速启动

前置条件：Python 3.12+、本地 MySQL 8。

1. 复制配置并填写：

```bash
cp .env.example .env
```

`.env` 中的 `DATABASE_URL` 和 `DEEPSEEK_API_KEY` 按实际填写。

2. 创建数据库：

```sql
CREATE DATABASE IF NOT EXISTS exam_project CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

3. 安装依赖并执行迁移：

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\alembic upgrade head
```

4. 启动：

```bash
.venv\Scripts\python main.py
```

服务默认运行在 `http://127.0.0.1:8000`，接口文档在 `/docs`。

## 一键启动

Windows 下直接运行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

Linux / macOS 下运行：

```bash
bash scripts/start.sh
```

脚本会自动创建虚拟环境（如不存在）、安装依赖、执行迁移并启动服务。

## API 调试

使用 [api.http](api.http) 可直接在 IntelliJ IDEA / PyCharm 的 HTTP Client 中调试。上传接口需要准备一个 `test.wav` 文件。

## 数据库表设计

### recordings

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | varchar(32) | 录音 ID |
| file_name | varchar(255) | 原始文件名 |
| file_path | varchar(512) | 本地磁盘路径 |
| file_size | bigint | 文件大小 |
| extension | varchar(16) | 扩展名 |
| created_at | datetime | 创建时间 |

### tasks

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | varchar(32) | 任务 ID |
| recording_id | varchar(32) | 关联录音 |
| status | varchar(20) | pending / transcribing / summarizing / done / failed |
| stage | varchar(20) | 当前处理阶段 |
| transcript | text | 转写文本 |
| summary_json | json | 结构化摘要 |
| error_message | varchar(512) | 错误信息 |
| retry_count | int | 手动重试次数 |
| auto_retry_count | int | 自动重试次数 |
| created_at / updated_at | datetime | 创建 / 更新时间 |
| started_at / finished_at | datetime | 开始 / 结束时间 |

`tasks.recording_id` 外键关联 `recordings.id`，删除录音时级联删除任务。

## 技术取舍

- **`asyncio.Queue` 而不是 Celery/Redis**：项目规模小，内存队列足够，依赖更少；3 个 worker 保证并发可控。
- **异步 SQLAlchemy + aiomysql**：与 FastAPI 异步模型一致，避免阻塞事件循环。
- **Alembic + 启动自动建表**：既保留版本化迁移，也保证新环境直接启动可用。
- **重启行为**：服务重启后，内存队列中未完成的任务不会自动恢复，会停留在中间状态；这是当前已知限制。

## 已知问题与未完成项

- 未实现服务重启恢复（加分项 2）
- 未实现上传幂等（加分项 4）
- 未做公网部署（加分项 7）
- 未实现用户鉴权（题目明确不考察）

## 测试

测试使用独立的 `exam_project_test` 数据库：

```sql
CREATE DATABASE IF NOT EXISTS exam_project_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

```bash
.venv\Scripts\python -m pytest -q
```

Windows 下也可以直接运行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_tests.ps1
```

