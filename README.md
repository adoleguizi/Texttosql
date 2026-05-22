# TextToSQL

自然语言转 SQL 查询系统，面向企业内部数据查询场景。用户输入自然语言问题，系统自动生成并执行 SQL，返回业务友好的中文回答。

## 环境要求

- **Python >= 3.14**
- **uv** 包管理器（推荐，已提供 `uv.lock`）
- MySQL 数据库（或其他 SQLAlchemy 支持的数据库）

## 快速开始

### 1. 安装 uv

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 2. 克隆项目并安装依赖

```bash
git clone <仓库地址>
cd Texttosql

# 创建虚拟环境并安装所有依赖
uv sync
```

### 3. 配置环境变量

项目提供了 `.env.example` 作为模板，复制并修改：

```bash
cp .env.example .env
```

然后编辑 `.env`，填入你的数据库和 LLM 配置：

```ini
# ===== 数据库配置 =====
DB_DIALECT=mysql
DB_DRIVER=pymysql
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USERNAME=root
DB_PASSWORD=你的密码
DB_DATABASE=texttosql

# ===== LLM 配置 =====
DASHSCOPE_API_KEY=你的API密钥
DASHSCOPE_BASE_URL=https://api.deepseek.com
DASHSCOPE_MODEL=deepseek-v4-pro
```

> **支持的数据库**：MySQL、PostgreSQL、SQLite 等（通过 SQLAlchemy 方言）。
> **支持的模型**：DeepSeek、阿里百炼 DashScope、OpenAI 等任何兼容 OpenAI API 的服务。

### 4. 验证环境

```bash
# 检查数据库连接，列出所有表
uv run python check_db.py

# 查看某张表的 schema
uv run python ceshi.py
```

### 5. 运行

```bash
# 交互式运行（预置了 4 个示例问题）
uv run python agent_test.py

# 或运行最小示例
uv run python examples/run_agent_demo.py
```

### 6. 在代码中使用

```python
from texttosql.agent import run_agent

result = run_agent("昨天销售额最高的10个商品是什么？")
print(result["answer"])
```

## 项目结构

```
Texttosql/
├── src/texttosql/           # 核心包
│   ├── agent/               # Agent 构建、Prompt、运行器
│   │   ├── runner.py        # run_agent() 入口函数
│   │   ├── builder.py       # LLM 模型构建、工具调用执行器
│   │   └── prompt.py        # 系统提示词模板
│   ├── db/                  # 数据库层
│   │   ├── config.py        # 从 .env 加载数据库配置
│   │   └── utils.py         # DatabaseUtils（引擎、schema检查、SQL校验）
│   ├── tools/               # LangChain 工具
│   │   └── sql_tools.py     # 列举表、查schema、校验SQL、执行SQL
│   └── logging/             # 结构化日志（loguru + stdlib 双后端）
├── examples/                # 示例脚本
├── agent_test.py            # 主测试脚本
├── pyproject.toml           # 项目元数据与依赖
└── uv.lock                  # 锁定的依赖版本
```

## 工作流程

1. **问题理解** — 改写用户问题，提取关键词、指标、维度、时间范围
2. **Schema 检索** — 召回相关表、字段、关联关系
3. **SQL 生成** — 生成只读 SQL（仅 SELECT）
4. **SQL 校验** — EXPLAIN 语法校验 + 语义一致性检查
5. **重试机制** — 校验失败时自动重试，最多 N 次
6. **执行查询** — 带行数限制和超时的安全执行
7. **结果生成** — 将结构化结果转为自然语言回答

## 安全机制

- **仅读限制** — 只允许 `SELECT` / `EXPLAIN` / `SHOW`，拒绝 `INSERT`/`UPDATE`/`DELETE`/`DROP`
- **EXPLAIN 预检** — 先生成执行计划验证 SQL 语法
- **行数限制** — 强制 `LIMIT` 子句，防止全表扫描
- **只读事务** — 所有查询在只读数据库连接上执行

## 常用命令

| 命令 | 说明 |
|------|------|
| `uv sync` | 安装/同步依赖 |
| `uv sync --dev` | 安装含开发依赖 |
| `uv run python check_db.py` | 测试数据库连接 |
| `uv run python agent_test.py` | 运行 Agent 测试 |
| `uv run python -m texttosql` | 以模块方式运行 |