# Git Task History v0.6 使用指南

[返回首页](../README.zh-CN.md) · [English](guide.md)

## 任意 AI 工具都能使用的工作流

把完整的 Skill 目录放在 AI 可读取的位置，告诉它读取其中的 `SKILL.md`。运行脚本时在目标 Git 工作树里操作，使用安装目录中的脚本绝对路径。即使客户端没有技能目录、插件系统或 Hooks，也能在具备本地执行权限时使用这一流程。

1. **查询历史**。直接运行 `history.py context` 和 `history.py timeline --json`。不需要安装任何自动记录配置。下文的 `gth` 代表用 Python 运行 `scripts/history.py`。
2. **让 AI 代管快照**。授权编辑并要求记录后，AI 先确认没有其他手动或自动任务正在写入，再运行 `gth start "功能描述" --actor "工具名"`。它保留输出中的 `[start]` 编号，完成编辑后运行 `gth finish --expect-start START_ID`。编号过期时停止。新文件需要显式加 `--include`。这种方式按声明的工具名记录，不能证明每行都是这个工具写的。
3. **延续到新会话**。运行 `scripts/auto.py instructions` 可打印简短的常驻规则，供你选择加入工具指令。脚本不会替你修改项目规则。AI 没有读取说明或忘记执行时，可能漏记。用 `gth list` 核对。
4. **有自动记录时**。已有当前客户端自动适配的会话不要再手动包一层。其他工具的安装状态不能证明当前客户端已启用。命令行只能在脚本和项目位于同一执行环境时访问同一份历史。

## 升级与验证

### Skills CLI

全局安装后用 `npx skills list -g` 核对位置。共享目录通常为 `~/.agents/skills/git-task-history`。没加 `-g` 时请在项目的 `.agents/skills/` 下查找，按实际位置替换下方脚本路径。长期使用自动记录推荐全局安装。避免在同一路径混用 Git 克隆和 CLI 安装。

- **升级**时先保存自行修改的文件，再按原来的范围和客户端重新执行[安装命令](../README.zh-CN.md#快速安装)，跳过下方 Git 拉取命令。
- **验证**时在可信项目里按下方说明定义 Python 快捷命令，运行 `gth context`。自动记录按需启用。例如，运行 `auto_history install --host claude` 和 `auto_history status`，为当前项目配置 Claude Code 并检查状态。
- **卸载**时先停用已启用的自动记录，例如 `auto_history uninstall --host claude`。再运行 `npx skills remove git-task-history -g`，核对要移除的客户端。项目级安装去掉 `-g`。

### Git 克隆

仅当 Skill 目录本身是此仓库的独立克隆且没有本地修改时，才运行以下 Git 升级命令。

### Windows PowerShell

确保 Git 和 Python 3.11+ 在工具的 PATH 中，使用本地磁盘和正斜杠 Git 路径。Claude Code 的共享目录使用目录联接。下列函数只在当前 PowerShell 会话中有效。首次安装见首页。

```powershell
$skill = Join-Path $HOME '.agents/skills/git-task-history'
function auto_history { python.exe -I -B -X utf8 "$skill/scripts/auto.py" @args }
function gth { python.exe -I -B -X utf8 "$skill/scripts/history.py" @args }
if (Test-Path -LiteralPath "$skill/.git") {
    git -C $skill pull --ff-only
    if ($LASTEXITCODE -eq 0) { auto_history install }
}
auto_history status
gth list
```

旧版 PowerShell 重定向可能改变二进制补丁编码。优先使用下文的 `feature extract --output`。

### macOS / Linux

在需要记录的项目根目录执行。已安装旧版的用户可以保留原有记录。

```sh
skill="$HOME/.agents/skills/git-task-history"
test -d "$skill/.git" && git -C "$skill" pull --ff-only &&
python3 -I -B "$skill/scripts/auto.py" install
```

安装器根据配置目录或命令检测工具，合并用户级 Hooks。Claude Code 还会获得指向同一份 Skill 的个人目录链接。遇到已有的其他同名 Skill、异常 JSON 或符号链接配置，先处理提示再重试。

```sh
gth() { python3 -I -B "$HOME/.agents/skills/git-task-history/scripts/history.py" "$@"; }
auto_history() { python3 -I -B "$HOME/.agents/skills/git-task-history/scripts/auto.py" "$@"; }
auto_history status
```

`configured` 只表示配置匹配。审核各工具的信任提示，重新启动本地会话。让一个工具改一行已跟踪的代码，等这一轮结束，再到另一工具里问「列出最近的 Git Task History 任务」。也可以运行文末的 `gth list` 核对执行者和时间。

| 目标 | 在定义以上快捷命令后运行 |
| --- | --- |
| 添加开发目录及其下所有可信项目 | `auto_history install --trust "$HOME/Developer"` |
| 只配置 Claude Code | `auto_history install --host claude --trust "$PWD"` |
| 只停用 Cursor 自动记录 | `auto_history uninstall --host cursor` |
| 移除所有自动记录 Hooks | `auto_history uninstall` |

`--host` 支持 `codex`、`claude`、`cursor`、`dsh`、`zcode`，可重复。未指定 `--trust` 时安装器默认添加当前 Git 项目。传入目录会追加授权，缩小范围时先卸载对应工具的 Hooks，再按新范围安装。卸载后重启会话，历史仍保留。若要完全移除，请先停用 Hooks，再移除 Skill 文件夹。

## 各工具如何记录

| 本地工具 | 用户配置 | 一次记录的范围 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/hooks/) | `~/.codex/hooks.json` | 首次命令或补丁至结束或中断。请在设置的 Hooks 或 CLI 的 `/hooks` 审核。 |
| [Claude Code](https://code.claude.com/docs/en/hooks) | `~/.claude/settings.json` | 首次写入、编辑或命令至结束、失败或中断。缺少提示 ID 时按会话匹配。 |
| [Cursor Agent](https://cursor.com/docs/agent/hooks) | `~/.cursor/hooks.json` | 单根工作区中提交提示至 Agent 停止。Tab 补全不单独记录。 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/cli/reference/README.md) | `$DSH_HOME/cordis.patch.yml`，默认 `~/.dsh` | 原生插件监听本地文件写入、编辑、补丁、Shell 和任务结束。跳过远程执行主机。 |
| [ZCode Agent](https://zcode.z.ai/cn/docs/hooks) | `~/.zcode/cli/config.json` | 提交请求或首次相关工具调用至 Stop，按会话匹配。工具调用失败后允许重试。 |

用 `auto_history install --host dsh --host zcode` 只为这两个客户端安装。DSH 需要支持用户级 Cordis patch 的本地运行环境。安装器在 YAML 列表中维护独立标记段，遇到不兼容格式或已被手动修改的段会停止。ZCode 使用进程参数数组。若已有停用的其他钩子，先在 ZCode 中自行审核。安装后重启客户端并实际编辑一次。

- 支持自定义 `CODEX_HOME` 和 `CLAUDE_CONFIG_DIR`。授权目录与等待中的轮次保存在 `~/.local/state/git-task-history`。Codex 明确拒绝信任的项目会被跳过。仅在已授权的项目中使用本地命令 Hooks，不覆盖云端代理。
- 在本地直接打开目标项目。当前工作目录和 Git 根目录都必须在授权范围内。若记录缺失，请检查当前分支、工作树、Hook 信任状态、是否启用相关事件以及项目范围。仅用未监听的工具编辑、切换分支、改写提交历史、异常退出或 Hook 超时都可能漏记。
- 每轮按变动的文件名生成标签。默认记录已跟踪文件，以及本轮新建、未忽略且符合类型和名称筛选的常见源码或文档文件，每个新文件最多 1 MiB。名称筛选无法识别文件内的敏感内容。需要处理已有未跟踪文件时请用手动模式。
- 升级后重新安装并审核新增的编辑 Hook。执行回退和异常恢复时请先暂停其他写入。

## 在终端使用

进入**要开发的项目**，在当前终端定义快捷命令。若安装在其他位置，请替换脚本路径。

```sh
gth() { python3 "$HOME/.agents/skills/git-task-history/scripts/history.py" "$@"; }
gth status
gth start "调整重试次数" --actor "Codex"
# 在这里完成本次代码修改
gth finish
gth list
```

在列表中找到 `[task]` 行的任务 ID。对应的 `[start]` 行是这次修改前的状态。使用时把下表中的大写占位符换成实际 ID。

| 想做什么 | 命令 |
| --- | --- |
| 查看每行最后一次修改来源 | `gth blame src/retry.ts` |
| 将一个任务导出到新的补丁文件 | `gth export TASK_ID > retry.patch` |
| 对比两个任务的实现 | `gth compare TASK_A TASK_B` |
| 预览撤销一次任务 | `gth undo TASK_ID` |
| 预览恢复到指定快照 | `gth restore SNAPSHOT_ID` |
| 结束未完成的记录，保留修改并将来源标为未知 | `gth cancel` |

### 应用预览

先看差异，再用预览输出的确认码执行同一条命令，例如 `gth undo TASK_ID --apply PREVIEW_CODE`。计划变化后需要重新预览。若操作涉及已有暂存修改的文件，或发生合并冲突，工具会停止。

**撤销任务**通过三方合并反向应用一次修改，尽量保留后续编辑。**恢复快照**把记录范围内的工作文件恢复到指定状态，可能覆盖之后的改动。两者在写入前都会先保存一份 `[before]` 快照。需要反悔时，用 `gth restore BEFORE_ID` 预览恢复。操作不会移动 HEAD 或暂存文件。完成后请核对结果并运行相关测试。

### 新文件和多方案比较

- 默认记录已跟踪文件的工作区内容。已有的未跟踪文件，在开始时用 `gth start "调整重试次数" --actor "Human" --include src/retry.ts` 纳入。任务中新建的文件可以在结束时用 `gth finish --include src/new.ts` 纳入。多个文件重复使用该选项，路径相对仓库根目录。上次快照中仍存在的文件会继续跟踪。忽略规则排除的未跟踪文件不会加入。
- 比较两种实现时，先记录 A，恢复到 A 的开始快照，再记录 B。若起点不同，工具会分别展示两个补丁。要在其他分支使用导出的补丁，先在目标分支执行 `git apply --check retry.patch`。补丁可能依赖之前的修改。
- 任务历史按本地工作树和分支保存在 `refs/worktree/task-history/`。手动任务请在提交前结束。切换分支前先结束所有任务。快照内容保存在 Git 对象库中，移除 Skill 后仍会保留。
- 手动模式下，记录期间纳入的改动归给声明的执行者。手动记录时请只保留一位写入者。
- 请使用常规工作树。暂不支持稀疏检出、子模块和未解决的合并冲突。

## 时间线、搜索与按文件撤销

先定义上面的两个快捷命令。把任务 ID、路径和预览码替换为实际值。最后一条撤销命令会应用改动，确认预览后才执行。

```sh
gth timeline --limit 10
gth search --actor Claude --path login --removed retryLimit
gth search --function retry --since 2026-01-01 --until 2026-01-31 --json
gth search --added 'retry = 3'
gth search --code timeout --text login
gth annotate TASK_ID --title "Login retries" --note "Review timeout"
gth undo TASK_ID --path src/login.ts --path src/retry.ts
gth undo TASK_ID --path src/login.ts --path src/retry.ts --apply PREVIEW_CODE
auto_history doctor
```

- 时间线按当前分支从新到旧显示任务，默认最多 20 条，`--limit 0` 显示全部。已撤销的任务仍可搜索，用 `gth list` 核对后续操作。旧快照可直接查询，无需迁移。
- `gth search 登录` 搜索原标签、标题、备注、路径、符号和改动行。各筛选条件同时生效，按不区分大小写的子串匹配。日期为本机时区，包含首尾日。路径、函数、代码和增删行条件须在同一文件命中。行数为整个任务的文本增删量，二进制文件另计。
- 函数名来自常见声明和 Git 差异标题，可能遗漏或误判，需结合补丁确认。摘要按需生成，AI 可在查询时解释意图。标题和备注单独保存在本地 Git 引用中，不改写任务 ID。传空字符串清除对应字段。
- `--path` 只接受项目根目录下的精确文件路径，可重复。重命名要同时选中旧路径和新路径。预览和应用须选择相同文件，冲突时停止。省略路径会撤销整个任务。
- `auto_history doctor` 按工作树和工具显示配置、授权范围、最近事件、上次成功记录与上次跳过原因。诊断从 v0.3 开始累计。未收到事件时无法判断客户端是否已信任。遇到中断或切换分支时，先检查未完成的记录。尚未进入受信任项目的事件不会写入诊断。

## v0.4 提交追溯、并行记录和异常恢复

以下命令使用上面的快捷方式。按场景分别使用，替换实际 ID 和预览码。确认差异后才运行带 `--apply` 的命令。

```sh
gth search --commit abc1234 --json
gth pending
gth recover WINDOW_ID save
gth recover WINDOW_ID save --apply PREVIEW_CODE
gth list
gth redo UNDO_ID
gth redo UNDO_ID --apply PREVIEW_CODE
```

### 如何判断来源

- 同一个工作树内的并行轮次会在最后一轮结束时一起写入。Codex 的 `apply_patch` 和 Claude Code 的编辑操作使用 `PreToolUse`、`PostToolUse`，Cursor 使用 `afterFileEdit`。工具核对声明的编辑与实际文件版本，再按写入者组合。只有能重放的连续修改才会在同一文件内拆分。任务列表顺序不等于提交时间。
- `Mixed` 表示有冲突或多种可能来源，`Unverified` 表示缺少可验证的文件事件。终端命令、无法重放的补丁、格式化、超过 1 MiB 的文件及手工编辑都可能无法确定来源。不要据此推断是人工编辑。需要明确记录手工修改时用上面的手动模式。若已逐项确认整份待确认补丁都是你写的，可运行 `gth annotate ID --human`。标记只改变查询显示，保留原始证据。
- 来源不确定的任务默认禁止撤销。先用 `gth export ID` 查看补丁，明确同意后才用 `gth undo ID --allow-uncertain` 预览。应用时保留相同选项。不要把整次混合修改当成某一个工具的操作。
- 自动记录支持同一分支上的连续普通提交，按变更路径关联提交，前缀至少 7 位。相关提交可能包含其他人的暂存内容。记录保存开始到结束的净变化，无法找回期间已抵消的修改。合并、改写历史和切换分支可能使窗口被搁置。

### 恢复与重做

- `pending` 显示当前工作树的窗口和可用的差异统计。未结束的窗口可能还在运行。先让所有写入者停止。相同会话开始新轮次或窗口超过 12 小时后，下次收到事件时会尝试保存中断记录。先查时间线中的 `recovered` 字段。
- `recover WINDOW_ID save` 预览并保存相对于开始快照的净变化，包括之后的修改。没有证据的部分单独标记。将模式换成 `discard` 仅关闭记录、保留文件，换成 `restore` 会把工作文件恢复到开始状态，可能移除本轮新文件和后续修改。分支、记录链或 HEAD 不符合恢复条件时停止。已提交的任务请先保存记录，再按任务撤销。对于搁置窗口，先在原分支检查。不要自动切换分支。
- 用 `gth list` 找到要重做的 `[undo]` 操作 ID。重做只反向应用那次撤销产生的差异，保留能合并的后续改动。遇到冲突、目标有暂存修改、预览过期或已重做时停止。撤销和重做都不移动 HEAD，不改写原提交。应用前生成 `[before]` 快照。


## 需求历史与提取

可以直接让 AI「找出登录重试涉及的任务，去掉无关文案，再从 main 提取到新分支」。下面是 AI 使用的命令，日常无需记忆。每个示例按需选择，先替换大写占位符。

```sh
gth feature list
gth feature suggest
gth feature create retry TASK_A TASK_B
gth feature parts TASK_C
gth feature add retry TASK_C --part PART_ID
gth feature remove retry TASK_B --path src/copy.ts
gth feature show retry
gth deps TASK_A
gth feature analyze retry
```

- 分组按工作树和分支保存。建议只读，默认看最近 80 个任务。重叠位置或同名定义占 35 分，同文件 20 分，引用关系 20 分，标签词 15 分，半小时内 10 分。25 分起列出候选。用 `feature index --limit 200` 可重建本地 SQLite 缓存，仅辅助建议。
- 创建、添加和移除会立即修改本地分组。空组可用 `feature create NAME`。按文件用 `--path`，按完整差异块用 `--part`，二者均可重复。相邻改动、新增、删除和二进制文件可能无法再拆。一个差异块可以属于多个需求。
- 依赖分析按差异块给出定义、引用、路径、行号及上下游关系。Python 尝试 AST。常见语言使用模式匹配。加 `--tree-sitter` 可调用当前 Python 环境中已安装的 tree-sitter 和对应语言包，缺少时回退。分析基于历史片段，重名、运行时依赖、跨语言调用或已删除的代码都可能产生误判。
- 查看 `feature show` 的共享项和 `feature analyze` 的风险。仅在核对后使用 `--allow-shared`、`--allow-uncertain` 或 `--review-risk`。冲突及检测到的悬空引用会阻止操作。需要时先调整分组或基线，再重新预览。

```sh
gth feature extract retry --base main --output retry.patch
gth feature extract retry --base main --branch feature/retry
gth feature extract retry --base main --commit
gth feature undo retry
gth feature restore retry UNDO_ID
```

提取从指定提交开始，按时间重放选中的差异，并用临时索引验证补丁。选择新补丁文件、新本地分支或带本地引用的独立提交之一。分支与提交需要 Git 作者配置。不会切换分支、暂存或推送。需求撤销按倒序合并。恢复使用这次 `[undo]` 的编号，只重放实际撤销的内容。三类操作均先预览，核对后用相同参数追加 `--apply PREVIEW_CODE`。

## 定位回归

传入日志片段、符号、文件或行号。得分按匹配线索排序，行号取历史差异块范围，不能证明因果。用已知正常和异常的任务编号验证未提交的代码。

```sh
gth diagnose "request failed" --log "at src/login.ts:42" --symbol retry
gth diagnose --path src/login.ts --line 42 --since 2026-01-01
gth bisect --good TASK_A --bad TASK_B --run python check.py
gth feature extract retry --base main --commit --test '["python","check.py"]'
```

只在可信项目中运行已授权的测试。`--run` 之后的全部参数构成命令，`--test` 接收 JSON 参数数组，预览和应用时均会运行。临时目录只包含快照文件，缺少 `.git`、未记录的依赖和密钥。测试仍有当前用户的系统权限。退出码 0 表示通过，1 表示失败，其他结果或超时无法判断。二分定位默认每次限时 60 秒，每个状态测两次，再线性核对整个区间，并在异常版本反向移除候选任务复测。结果反复、期间曾修复、缺少基线或反向验证失败时，不能确定唯一来源。


## 为其他工具接入事件

只需手动查询或让 AI 代管快照时，跳过本节。若客户端能发送事件，运行 `auto_history install --host generic` 为当前项目允许事件输入。它不会修改任何第三方工具的设置。让工具在每次编辑前后和整轮结束时分别调用 `scripts/auto.py event`，每次向标准输入传一个 JSON 对象，并等待执行完毕。下面是写入前的示例。

```json
{
  "source": "ExampleAgent", "cwd": "/absolute/project",
  "session_id": "s1", "turn_id": "t1", "event": "begin",
  "tool_use_id": "write-1", "tool_name": "write",
  "tool_input": {"file_path": "hello.py", "content": "print(42)\n"}
}
```

把 `cwd` 换成实际绝对路径。写入成功后发送同一对象并将 `event` 改为 `edit`。结束时保留来源、目录、会话和轮次编号，事件用 `completed`、`interrupted` 或 `error`，去掉工具字段。每次调用要有独立的工具编号。来源名仅限 1 至 48 位英文字母、数字、点、下划线或短横线。工具名支持 `write`、`edit` 和 `apply_patch`。无法核对的修改不会标为已验证。用 `auto_history doctor --host generic` 诊断，用 `auto_history uninstall --host generic` 停用。
