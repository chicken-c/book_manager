# 图书管理系统 Spec

> 学习项目：用 Vue 3 + FastAPI + MySQL 完整走一遍「前端 → 后端 → 数据库」的增删改查。
> 本文件是开发依据。按第 9 节的任务列表逐个实现，完成一个勾选一个。

## 1. 项目目标与范围

### 目标

- 掌握前后端分离项目的完整链路：Vue 页面 → HTTP 接口 → ORM → MySQL。
- 写出可运行的增删改查、可回归的接口测试，以及一份可照着走的本地运行流程。

### 包含

- 图书的新增、列表（分页 / 关键字搜索 / 分类筛选）、详情、编辑、删除。
- Swagger 文档（`/docs`）、pytest 接口测试、示例数据脚本。

### 不包含（明确不做）

- 登录与权限、借阅记录、独立分类表、图片上传、部署。
- Alembic 数据库迁移（用启动时 `create_all` 代替）。
- 前端路由（vue-router）、状态管理（Pinia）、CORS 中间件（用 Vite 代理代替）。

## 2. 技术栈

| 层 | 技术 | 版本 |
| --- | --- | --- |
| 运行时 | Python（Homebrew） | 3.14.10 |
| Web 框架 | FastAPI | 0.165.0 |
| ASGI 服务器 | Uvicorn[standard] | 0.55.0 |
| ORM | SQLAlchemy | 2.1.9 |
| MySQL 驱动 | PyMySQL[rsa] | 1.2.4 |
| 数据校验 | Pydantic / pydantic-settings | 2.14.4 / 2.16.3 |
| 测试 | pytest + httpx2 | 9.2.0 / 2.17.0 |
| 数据库 | MySQL（Docker） | 8.4 LTS |
| 前端框架 | Vue | 3.5.x |
| 构建工具 | Vite | 8.x |
| UI 组件库 | Element Plus | 2.14.x |
| HTTP 客户端 | Axios | 1.21.x |

### 版本说明（重要）

- 本机默认 `python3` 是系统自带的 3.9.6，不满足 FastAPI 的 `>=3.11` 要求；项目统一使用 Homebrew 安装的 **`python3.14`**。
- Starlette 1.10 的 `TestClient` 依赖 **`httpx2`**（不是 `httpx`），测试依赖安装 `httpx2==2.17.0`。
- MySQL 8.4 默认使用 `caching_sha2_password` 认证，PyMySQL 需要 `cryptography`，因此安装 **`pymysql[rsa]`**。

## 3. 目录结构

```
book_manager/
├── SPEC.md
├── docker-compose.yml            # 只负责启动 MySQL
├── docker/mysql/init/01-init.sql # 首次启动时创建测试库并授权
├── .gitignore
├── backend/
│   ├── .env.example              # 复制为 .env（.env 不入库）
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── seed.py                   # 示例数据脚本
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py               # FastAPI 实例、lifespan、路由注册
│   │   ├── config.py             # Settings（读 .env）
│   │   ├── database.py           # engine / SessionLocal / Base / get_db
│   │   ├── models.py             # Book 模型
│   │   ├── schemas.py            # 请求/响应模型
│   │   └── routers/
│   │       ├── __init__.py
│   │       └── books.py
│   └── tests/
│       ├── conftest.py
│       └── test_books.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js            # dev server 代理 /api -> 127.0.0.1:8000
    └── src/
        ├── main.js               # 挂载 Element Plus（中文语言包）
        ├── App.vue               # 页面壳
        ├── style.css
        ├── api/books.js          # axios 实例 + 接口封装 + 统一错误提示
        └── components/
            ├── BookList.vue      # 搜索栏 + 表格 + 分页 + 操作按钮
            └── BookFormDialog.vue# 新增/编辑共用表单弹窗
```

## 4. 数据库设计

- MySQL 8.4（Docker），开发库 `book_db`，测试库 `book_db_test`（同一实例）。
- 字符集 `utf8mb4`。
- 建表：应用启动时 `Base.metadata.create_all()`；不使用 Alembic。修改字段后需要手动改表或删库重建（学习项目的取舍）。

表 `books`：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INT | 主键，自增 | |
| title | VARCHAR(200) | NOT NULL | 书名 |
| author | VARCHAR(100) | NOT NULL | 作者 |
| isbn | VARCHAR(20) | NOT NULL，唯一索引 | ISBN，不做校验位校验 |
| category | VARCHAR(50) | NULL | 分类（自由文本） |
| price | DECIMAL(10,2) | NOT NULL，默认 0 | 价格，接口以 JSON 数字传输 |
| published_date | DATE | NULL | 出版日期 |
| created_at | DATETIME | NOT NULL | 写入时由 Python 生成 UTC 时间 |
| updated_at | DATETIME | NOT NULL | 更新时自动刷新 |

### 时间约定

- 数据库存 UTC（MySQL `DATETIME` 不带时区）。
- Python 写入用 `datetime.now(timezone.utc)`；读出后按 UTC 解释。
- 接口输出 ISO 8601 带时区，例如 `2026-12-03T10:00:00Z`。
- 前端用 `new Date(...)` 转换为本地时区显示。

### 金额约定

- 数据库用 `DECIMAL(10,2)`。
- 接口用 JSON 数字，最多两位小数（本项目金额只做展示，不做计算）。

## 5. API 设计

### 通用约定

- 统一前缀 `/api`，请求与响应均为 JSON（UTF-8）。
- 错误格式沿用 FastAPI 默认：业务错误 `{"detail": "..."}`，参数校验错误（422）`{"detail": [...]}`。
- 列表按 `id` 倒序。

### 接口一览

| 方法 | 路径 | 说明 | 成功 | 失败 |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | 健康检查 | 200 | |
| GET | `/api/books` | 列表：分页 + 搜索 + 筛选 | 200 | 422 |
| GET | `/api/books/{id}` | 详情 | 200 | 404 |
| POST | `/api/books` | 新增 | 201 | 409 / 422 |
| PUT | `/api/books/{id}` | 全量更新 | 200 | 404 / 409 / 422 |
| DELETE | `/api/books/{id}` | 删除 | 204 | 404 |

### GET /api/health

响应：`{"status": "ok"}`

### GET /api/books

查询参数：

| 参数 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| page | int | 1 | 页码，≥1 |
| page_size | int | 10 | 每页条数，1~100 |
| keyword | str | 无 | 书名或作者模糊匹配 |
| category | str | 无 | 分类精确匹配 |

响应 200：

```json
{
  "total": 12,
  "page": 1,
  "page_size": 10,
  "items": [
    {
      "id": 1,
      "title": "三体",
      "author": "刘慈欣",
      "isbn": "9787536692930",
      "category": "科幻",
      "price": 23.0,
      "published_date": "2008-01-01",
      "created_at": "2026-12-03T10:00:00Z",
      "updated_at": "2026-12-03T10:00:00Z"
    }
  ]
}
```

### GET /api/books/{id}

- 200：返回单本图书（结构同上方的 item）。
- 404：`{"detail": "图书不存在"}`

### POST /api/books

请求体：

```json
{
  "title": "三体",
  "author": "刘慈欣",
  "isbn": "9787536692930",
  "category": "科幻",
  "price": 23.0,
  "published_date": "2008-01-01"
}
```

- 201：返回创建后的图书（含 id 与时间字段）。
- 409：`{"detail": "ISBN 已存在"}`（数据库唯一约束冲突）。
- 422：参数校验失败（FastAPI 默认格式）。

### PUT /api/books/{id}

请求体与新增相同（全量更新，所有字段都要传）。

- 200：返回更新后的图书。
- 404：图书不存在。
- 409：修改后的 ISBN 与其它图书重复。
- 422：参数校验失败。

### DELETE /api/books/{id}

- 204：删除成功，无响应体。
- 404：图书不存在。

### 字段校验（Pydantic）

| 字段 | 规则 |
| --- | --- |
| title | 必填，1~200 字符，自动去首尾空格 |
| author | 必填，1~100 字符，自动去首尾空格 |
| isbn | 必填，1~20 字符，去首尾空格；唯一性由数据库唯一索引保证 |
| category | 可空，≤50 字符；空字符串视为 null |
| price | ≥0，最多两位小数，默认 0 |
| published_date | 可空，格式 `YYYY-MM-DD` |

## 6. 后端设计

- 分层：router → SQLAlchemy Session（`Depends(get_db)`）→ MySQL。
- `config.py`：pydantic-settings 读取 `backend/.env` 中的 `DATABASE_URL`。
- `database.py`：`engine`（`pool_pre_ping=True`）、`SessionLocal`（`expire_on_commit=False`）、`Base`、`get_db`。
- `main.py`：lifespan 启动时 `create_all` 建表，注册 `routers/books`。
- ISBN 重复：捕获 `IntegrityError`（MySQL 错误码 1062）→ `rollback()` → 返回 409。
- 时间：模型默认值用 `datetime.now(timezone.utc)`，响应模型把读完的 naive datetime 标记为 UTC。

## 7. 前端设计

单页应用：`App.vue` 只有标题栏，主体是 `BookList.vue`。

- 顶部工具栏：关键字输入框、分类输入框、查询 / 重置按钮、新增按钮。
- `el-table` 展示图书，`v-loading` 显示加载状态，空数据显示「暂无图书」。
- `el-pagination` 分页（每页 10/20/50 可切换）。
- 新增/编辑共用一个 `BookFormDialog.vue`（`el-dialog` + `el-form`），编辑时回填数据。
- 删除用 `ElMessageBox.confirm` 二次确认；成功后 `ElMessage` 提示并刷新列表。
- 所有请求走 axios 实例（`baseURL: '/api'`）；响应拦截器统一用 `ElMessage` 显示错误，区分业务错误（`detail` 为字符串）与校验错误（`detail` 为数组）。
- 开发环境由 Vite 把 `/api` 代理到 `http://127.0.0.1:8000`，后端不配置 CORS。

## 8. 本地运行

```bash
# 1. 启动 MySQL（需先打开 Docker Desktop）
docker compose up -d
docker compose ps                     # STATUS 应为 healthy

# 2. 启动后端（新终端）
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload         # http://127.0.0.1:8000/docs

# 3. 启动前端（新终端）
cd frontend
npm run dev                           # http://localhost:5173

# 后端测试（MySQL 需在运行）
cd backend && source .venv/bin/activate && pytest -v
```

## 9. 任务列表

### 开发约定

- 任务由你手动点名执行：只有你明确指定某个任务时才开始做，我不会自动进入下一个。
- 每个任务：实现 → 验收 → git commit（中文 message）→ 汇报 → 停下。
- 建议按依赖顺序推进；前置任务没完成时我会先提醒。

#### 阶段一：后端

- [x] **任务 0｜写入本 SPEC.md**
  - 产出：仓库根目录 `SPEC.md`
  - 验收：文件存在、内容完整；`git log` 出现第一次提交

- [x] **任务 1｜后端骨架与 Python 环境**
  - 产出：`.gitignore`、`backend/requirements.txt`、`backend/.env.example`、`backend/app/__init__.py`
  - 做法：`cd backend && python3.14 -m venv .venv`，激活后 `pip install -r requirements.txt`
  - 验收：`python -c "import fastapi, sqlalchemy, pymysql, pydantic_settings; print('ok')"`；`pip list` 中版本符合预期
  - 学习要点：venv、依赖锁定

- [x] **任务 2｜用 Docker Compose 启动 MySQL**
  - 产出：`docker-compose.yml`、`docker/mysql/init/01-init.sql`、`backend/.env`
  - 做法：MySQL 8.4，端口 3306，数据卷持久化，健康检查；初始化脚本创建 `book_db_test` 并授权给 `book_user`
  - 验收：`docker compose ps` 显示 healthy；`SHOW DATABASES` 能看到 `book_db` 与 `book_db_test`；Python 能连上并执行 `SELECT VERSION()`
  - 注意：初始化脚本只在数据卷为空（首次启动）时执行；如已启动过需 `docker compose down -v` 重建

- [ ] **任务 3｜FastAPI 应用骨架与数据库连接**
  - 产出：`app/config.py`、`app/database.py`、`app/main.py`（lifespan、`GET /api/health`）
  - 验收：`uvicorn app.main:app --reload` 启动；`curl http://127.0.0.1:8000/api/health` 返回 `{"status":"ok"}`；`/docs` 可打开
  - 学习要点：routing、依赖注入、配置外置

- [ ] **任务 4｜图书模型与请求/响应 Schema**
  - 产出：`app/models.py`（Book）、`app/schemas.py`（BookCreate/BookUpdate/BookRead/BookPage）；lifespan 调用 `create_all`
  - 验收：重启后 `SHOW CREATE TABLE book_db.books\G` 能看到完整字段和 isbn 唯一索引；用 Python 快速验证一个合法/非法 payload
  - 学习要点：SQLAlchemy 2.x 声明式模型、Pydantic 校验、UTC 时间处理

- [ ] **任务 5｜新增图书接口**
  - 产出：`app/routers/books.py`（POST）、`main.py` 注册路由
  - 验收：POST 返回 201；重复 ISBN 返回 409；缺 `title` 返回 422
  - 学习要点：HTTP 语义、数据库唯一约束与 `IntegrityError` 处理

- [ ] **任务 6｜列表与详情接口**
  - 产出：GET `/api/books`（分页、keyword、category）、GET `/api/books/{id}`
  - 验收：列表返回 `{total,page,page_size,items}`；翻页与过滤生效；不存在的 id 返回 404
  - 学习要点：`select()`、`func.count()`、offset/limit

- [ ] **任务 7｜更新与删除接口**
  - 产出：PUT `/api/books/{id}`、DELETE `/api/books/{id}`
  - 验收：更新后返回新值且库中已变；删除返回 204，再查 404；更新不存在 404；改成已存在的 ISBN 返回 409
  - 学习要点：会话事务、更新与 `onupdate`、204 语义

- [ ] **任务 8｜接口自动化测试**
  - 产出：`backend/pytest.ini`、`tests/conftest.py`、`tests/test_books.py`
  - 做法：conftest 在导入 app **之前**把 `DATABASE_URL` 指向 `book_db_test`；`with TestClient(app)` 触发 lifespan；每个用例前 TRUNCATE
  - 验收：`pytest -v` 约 8 个用例全部通过；开发库数据不受影响
  - 学习要点：TestClient、环境隔离、测试数据清理

- [ ] **任务 9｜示例数据脚本**
  - 产出：`backend/seed.py`（约 12 本中文书，按 ISBN 幂等插入）
  - 验收：`python seed.py` 后列表 total ≥ 12；重复执行不重复插入
  - 学习要点：独立脚本复用 ORM 层

#### 阶段二：前端

- [ ] **任务 10｜初始化前端项目**
  - 产出：`frontend/`（Vite + Vue JavaScript 模板）、`vite.config.js` 代理、`main.js` 挂载 Element Plus（zh-cn）、`App.vue` 改为标题壳、清理模板示例组件
  - 做法：`npm create vite@latest frontend -- --no-interactive --template vue --no-immediate`；`npm install`；`npm install axios element-plus`
  - 验收：`npm run dev` 打开 `http://localhost:5173` 显示「图书管理系统」；后端运行时 `curl http://localhost:5173/api/health` 经代理返回 `{"status":"ok"}`
  - 学习要点：Vite 开发服务器、代理、全局组件注册

- [ ] **任务 11｜图书列表页（含 API 封装）**
  - 产出：`src/api/books.js`、`src/components/BookList.vue`
  - 验收：表格显示示例数据；分页切换正确；加载状态可见
  - 学习要点：axios 实例、拦截器、`v-model`、组件数据流

- [ ] **任务 12｜搜索与分类筛选**
  - 验收：关键字（书名/作者）与分类过滤生效；重置清空条件并回到第 1 页
  - 学习要点：查询参数传递

- [ ] **任务 13｜新增图书**
  - 产出：`src/components/BookFormDialog.vue`（新增模式）
  - 验收：必填校验生效；保存成功提示并刷新列表
  - 学习要点：`el-form` 校验、父子组件通信（props / emits）

- [ ] **任务 14｜编辑图书**
  - 验收：点击编辑回填数据；保存后列表更新
  - 学习要点：同一弹窗复用两种模式

- [ ] **任务 15｜删除图书**
  - 验收：二次确认；取消不删除；确认后删除并刷新；当前页删空时回到上一页

- [ ] **任务 16｜收尾与端到端验收**
  - 内容：空状态、错误提示检查、样式微调；按第 10 节清单完整走查；在 SPEC 中勾选任务

## 10. 端到端验收清单

1. `docker compose up -d` 后 MySQL 状态为 healthy；
2. `pytest -v` 全绿；
3. 打开 `/docs`，五个 CRUD 接口均可操作；
4. 前端页面：列表有数据、分页正确；
5. 新增一本书 → 列表顶部出现；
6. 编辑 → 列表更新；
7. 删除 → 列表移除，提示「删除成功」；
8. 搜索关键字、按分类筛选、重置均正确；
9. 重复 ISBN 新增 → 页面提示「ISBN 已存在」；
10. 后端未启动时，页面给出可理解的错误提示。

## 11. 常见问题

- `python3 --version` 是 3.9：改用 `python3.14`。
- Docker 连不上：先打开 Docker Desktop，`docker info` 能返回再继续。
- 初始化脚本没跑：只在空数据卷时执行，`docker compose down -v && docker compose up -d`。
- 端口被占用：修改 compose 的映射端口，并同步 `.env` 中的 `DATABASE_URL`。
- 时间显示差 8 小时：库里存的是 UTC，接口输出带时区，浏览器会自动转成本地时间。

## 12. 后续可扩展（不做，供以后练习）

登录鉴权、独立分类表、借阅记录、Alembic 迁移、Element Plus 按需引入、CORS、前端路由、部署（Dockerfile + Nginx）。
