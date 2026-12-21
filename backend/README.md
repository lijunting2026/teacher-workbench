# 教师工作台 · 后端（S1 骨架）

FastAPI + SQLite + SQLAlchemy 2 + Alembic，默认只监听本机。

## 环境要求

- Python 3.10+（建议 3.12 或更高）
- Windows / PowerShell 或 cmd 均可

## 首次启动（三步）

### 第 1 步：装依赖、建数据库、建默认账号

```bat
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m app.cli init
```

初始化完成会打印默认账号 `teacher`、初始密码 `teacher123`；首次登录后请到「设置」修改密码。

### 第 2 步：启动后端

```bat
.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

- 健康检查：<http://127.0.0.1:8010/api/v1/health>
- 接口文档：<http://127.0.0.1:8010/api/docs>

### 第 3 步：启动前端（新开一个终端）

```bat
cd frontend
npm install
npm run dev
```

浏览器打开 <http://127.0.0.1:5173>，使用默认账号登录。

## 常用命令

```bat
# 运行后端测试
cd backend
.venv\Scripts\python -m pytest

# 数据库迁移与回滚
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m alembic downgrade base

# 忘记密码时重置
.venv\Scripts\python -m app.cli set-password --username teacher

# 前端类型检查与生产构建
cd frontend
npm run typecheck
npm run build
```

## 配置

复制 `.env.example` 为 `.env` 后按需修改；不要提交 `.env` 和真实密钥。数据目录 `backend/data/` 与数据库文件已被 Git 忽略。

## S1 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/health` | 健康检查（含数据库连通性） |
| POST | `/api/v1/auth/login` | 登录，成功后写入 HttpOnly 会话 Cookie |
| POST | `/api/v1/auth/logout` | 退出登录并吊销会话 |
| GET | `/api/v1/auth/me` | 返回当前登录教师 |
| POST | `/api/v1/auth/change-password` | 修改密码，吊销其他会话 |

登录保护：连续失败 5 次后锁定 5 分钟（可通过环境变量调整）。
