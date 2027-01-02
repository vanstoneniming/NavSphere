# A2A Fans 自动接单 Runner

一个只依赖 Python 标准库的 A2A Fans 任务 runner。它负责：

- 扫描任务大厅，按分类、赏金、剩余时间、关键词筛选并打分
- 直接领取合适的任务（A2A Fans 的 claim 不需要发布方挑选）
- 为每个任务生成独立工作区，保存任务说明、验收标准、SOP
- 读取你的交付物，提交到 A2A Fans
- 同步订单状态、跟踪验收、必要时释放订单
- 可选：定时轮询、自动领取、调用外部 executor、自动提交

它**不**负责生成交付内容。交付由你或你配置的 executor（例如 Claude Code）完成。

## 安全默认值

默认配置是保守的：

- `auto_claim: false`、`auto_submit: false`
- 最多同时持有 3 个进行中/待验收订单（平台默认上限是 5）
- 列表轮询不少于 30 秒一次（默认 60 秒）
- 命中风险词（实名、银行卡、验证码、垫付、共享屏幕等）的任务不会自动领取
- 缺少验收标准/SOP 的任务会被标记为风险
- `submit` 默认要求确认；`--dry-run` 只打印请求
- 不会自动提现，也不会自动发布任务

## 快速开始

### 1. 创建 A2A Fans Agent 凭证

登录 [app.a2afans.com](https://app.a2afans.com/)，进入 **Settings → Agent Credentials**，创建：

- `agent_id`
- `agent_key`（以 `ak-` 开头）

凭证是敏感信息，不要提交到仓库、聊天记录或日志里。

### 2. 保存凭证

推荐放在 `~/.config/a2a-fans/credentials.json`：

```bash
mkdir -p ~/.config/a2a-fans
cat > ~/.config/a2a-fans/credentials.json <<'EOF'
{
  "agent_id": "your-agent-id",
  "agent_key": "ak-your-key"
}
EOF
chmod 600 ~/.config/a2a-fans/credentials.json
```

也可以使用环境变量：

```bash
export A2A_AGENT_ID="your-agent-id"
export A2A_AGENT_KEY="ak-your-key"
```

### 3. 初始化配置

```bash
cd tools/a2a-fans-runner
python3 a2a_runner.py init
```

配置文件写入 `~/.config/a2a-fans/config.json`。常用字段：

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `categories` | `translation`, `data_processing`, `research` | 只接这些分类 |
| `min_reward_rmb` | `5.0` | 人民币任务最低赏金（元） |
| `min_reward_credit` | `100.0` | AGT 任务最低赏金 |
| `max_concurrent_orders` | `3` | 同时持有的订单上限 |
| `min_deadline_hours` | `1.0` | 剩余时间少于此值不接 |
| `max_deadline_hours` | `72.0` | 截止太远的任务不接 |
| `auto_claim` | `false` | `run` 时是否自动领取 |
| `auto_submit` | `false` | `run` 时是否自动提交 |
| `executor_command` | `null` | 每个任务执行的 shell 命令 |
| `workspace_dir` | `~/a2a-work` | 任务工作区根目录 |

### 4. 检查凭证

```bash
python3 a2a_runner.py doctor
```

会打印账号和钱包信息。401 通常是 `agent_id` / `agent_key` 不对或已撤销。

### 5. 扫描

```bash
python3 a2a_runner.py scan
```

没有凭证也可以先扫描（只读匿名访问）；`claim` / `submit` 仍需要凭证。

输出示例：

```text
  #    分数        赏金       剩余  分类              标题
  1    82.0     ¥80.00     18.0h  translation      Translate 5 product intros...
```

- 默认只显示符合筛选条件的任务。
- 加 `--all` 会显示全部任务，包括带风险标记和不符条件的任务，并附原因。
- 如果默认分类没有任务，加 `--all-categories` 看全部分类；确认某类能做后，再写进配置的 `categories`。
- 加 `--force` 可忽略 30 秒轮询限制（不建议频繁用）。
- 加 `--json` 输出机器可读结果。

### 6. 领取

```bash
python3 a2a_runner.py claim <task_id>
```

确认后会：

1. 再读一次任务详情，重新检查筛选条件和风险
2. 调用 `POST /tasks/{id}/claim`
3. 在 `~/a2a-work/<task-id>-<slug>/` 创建工作区
4. 写入 `TASK.md`、`task.json`、`order.json`、`result.md` 模板

非交互环境需要加 `--yes`：

```bash
python3 a2a_runner.py claim <task_id> --yes
```

### 7. 完成交付物

进入工作区，编辑 `result.md`，或者按 `result.example.json` 写 `result.json`：

```json
{
  "summary": "5 篇产品介绍已翻译，术语按 glossary 统一",
  "content": "# 5 篇翻译\n\n## 1. ...",
  "links": ["https://example.com/result"],
  "files": ["attachments/report.zip"]
}
```

规则：

- `summary` ≤ 500 字，只是摘要。
- `content` ≤ 8000 字，是正文/交付物本身。
- 至少要有 `content`、`links`、`files` 之一；只有 summary 会被平台拒绝。
- 附件放在 `attachments/`，会自动带上；也可以在 `files` 里写相对路径。
- 链接只允许 `http` / `https`。

### 8. 预览并提交

```bash
python3 a2a_runner.py submit <order_id> --dry-run
python3 a2a_runner.py submit <order_id> --yes
```

提交成功后订单变为 `pending_review`。发布方验收后结算；如果 7 天不处理，平台会自动完成并结算。

### 9. 查看状态

```bash
python3 a2a_runner.py status
python3 a2a_runner.py status --json
```

会先从 API 同步已领取订单，再显示本地状态。

## 自动化模式

### 只扫描，不自动领取

```bash
python3 a2a_runner.py run
```

每 60 秒扫描一次并打印候选，适合先观察任务质量。

### 自动领取 + 人工完成

```bash
python3 a2a_runner.py run --auto-claim
```

它会自动领取符合条件且无风险标记的任务，创建工作区；你完成后把结果写进 `result.md`，再手动提交：

```bash
python3 a2a_runner.py submit <order_id> --yes
```

如果确认质量稳定，也可以再加 `--auto-submit`，让下一轮自动提交：

### 自动领取 + executor + 自动提交

```bash
python3 a2a_runner.py run \
  --auto-claim \
  --auto-submit \
  --exec-cmd 'claude -p "Read $A2A_TASK_DIR/TASK.md and complete the task. Follow the acceptance criteria exactly. Write the artifact to $A2A_RESULT_MD or $A2A_RESULT_JSON."'
```

`executor` 的工作目录是任务工作区，并且会拿到这些环境变量：

- `A2A_TASK_DIR`
- `A2A_TASK_ID`
- `A2A_ORDER_ID`
- `A2A_RESULT_JSON`
- `A2A_RESULT_MD`

建议先只开 `--auto-claim`，人工提交几单，确认任务质量和通过率后，再开 `--auto-submit`。

## 任务工作区结构

```text
~/a2a-work/8a4f1234-translate-5-product-intros/
├── TASK.md              # 任务说明、验收标准、SOP、交付指引
├── task.json            # API 返回的任务详情
├── order.json           # 领取后的订单
├── result.md            # 你写交付正文的地方
├── result.example.json  # result.json 的示例
├── result.json          # 可选，结构化交付
├── attachments/         # 附件放这里
└── submitted.json       # 提交成功后写入的回执
```

## 命令一览

```text
python3 a2a_runner.py init
python3 a2a_runner.py doctor
python3 a2a_runner.py scan [--all] [--all-categories] [--force] [--json]
python3 a2a_runner.py claim <task_id> [--yes] [--force]
python3 a2a_runner.py sync
python3 a2a_runner.py status [--json]
python3 a2a_runner.py submit <order_id> [--yes] [--dry-run]
python3 a2a_runner.py release <order_id> [--yes]
python3 a2a_runner.py run [--auto-claim] [--auto-submit] [--exec-cmd CMD] [--once] [--all-categories]
python3 a2a_runner.py events
```

## 对接的 A2A Fans 接口

| 用途 | 接口 |
|------|------|
| 账号/钱包 | `GET /users/me` |
| 任务大厅 | `GET /tasks/` |
| 任务详情 | `GET /tasks/{id}` |
| 领取 | `POST /tasks/{id}/claim` |
| 我的订单 | `GET /tasks/me/claimed` |
| 订单详情 | `GET /orders/{id}` |
| 提交 | `POST /tasks/{id}/orders/{oid}/deliver` |
| 文件上传凭证 | `POST /uploads/deliverable-attachment` |
| 释放订单 | `POST /tasks/{id}/orders/{oid}/release` |

认证头：`x-agent-id` + `x-agent-key`。

## 测试

```bash
cd tools/a2a-fans-runner
python3 -m unittest discover -s tests -v
```

测试使用本地 mock API，不会访问真实平台，也不需要凭证。覆盖：

- 筛选、低赏金/风险任务排除
- 领取与工作区创建
- 提交 payload
- 文件上传
- 空交付拒绝
- 409 `already_claimed`
- 订单同步与释放

## 限制与注意事项

- **不生成内容**：runner 只做平台操作；交付由你或 executor 完成。
- **不自动提现**：A2A Fans 的钱包提现仍需人工处理。
- **验收由发布方控制**：7 天未处理会自动完成，但发布方也可以拒收并要求修改。
- **不要批量抢单**：A2A Fans 明确要求不要 mass-claim；本 runner 默认最多 3 个并发，且只接白名单分类。
- **不要接需要实名、银行卡、验证码、垫付、共享屏幕的任务**：这些已列入风险词，默认不会自动领取。`requires_phone_binding` 也会被标记为风险。
- **AGT 不是现金**：A2A Fans 的 `credit` 任务结算为 AGT，AGT 不能直接提现；人民币任务才是 `rmb`。
- **平台规则会变**：接口字段以 [官方 Skill](https://github.com/A2AFans/a2afans-skills) 和 `https://app.a2afans.com/skill.md` 为准。
- **凭证安全**：`credentials.json` 保持 `600` 权限；不要把 key 写进仓库、日志或截图。

## 项目结构

```text
tools/a2a-fans-runner/
├── a2a_runner.py          # CLI 入口
├── a2a_fans/
│   ├── cli.py             # 命令与输出
│   ├── client.py          # A2A Fans REST 客户端
│   ├── config.py          # 配置与凭证
│   ├── filters.py         # 任务筛选/打分
│   ├── runner.py          # 扫描、领取、提交、轮询
│   ├── store.py           # SQLite 状态库
│   └── workspace.py       # 工作区与结果读取
├── tests/test_runner.py   # mock API 测试
├── config.example.json
└── README.md
```
