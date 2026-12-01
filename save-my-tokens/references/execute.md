# 执行、对比与退回命令

只有在以下两种情况才读本文件：
1. 体检流程里，前 6 块已全部过完（标 `✓` 或 `跳过`），你已经把完整改动总清单发给用户，并且**得到了用户对总清单的确认回复**；
2. 用户一上来就是为了**退回上次改动的某几项**，或者要求**整批回滚**。

脚本路径：`python3 <本 skill 目录>/scripts/slim.py`（Windows 上依次试 `python`、`py -3`，先读 `references/windows.md`），下面简写为 `slim`。

---

## 一、执行总清单（一次性备份并修改）

用户对总清单点头后，按下面 5 步一次做完（确认过的规则 diff 不用再问第二遍）：

1. **备份**：`slim backup --paths <这次要动的每个路径>`。要新建的路径（拆出去的新规则文件、入口 skill、skill 下沉的目的地）也一并列进去。HOME 之外的项目目录加 `--root <项目目录>`。记下输出的备份 ID。
2. **按项修改**：
   - **Claude Code 的 skill 状态**：用 `slim skills`，一次改一整组或点名的一批。
   - **Antigravity 的 skill 排除名单**：用 `slim skills --agent agy`（详细规则见 `references/antigravity.md`）。
   - **屏蔽 Claude Code 工具**：用 `slim deny`。`--nums` 给 `slim tools` 表里的编号（表是用 `--entry` 取的，这里带同一个 `--entry`），`--server` 屏蔽整个 MCP server；清单来自用户贴的 `/context` 时直接点完整工具名。恢复用 `--remove`。
   - **`settings.json`、`config.toml`、`mcp_config.json` 里的其他键**：用 `slim set`，同一个文件改多个键用 `--many <json文件>` 一次改完。这些文件里常有凭据，全程通过脚本按键操作，不打开全文。
   - **搬目录**：用 `slim move --backup <ID> --src <原路径> --dst <搬过去之后的完整路径>`（`--dst` 写到最后那一级名字，如 `<项目>/.claude/skills/<skill 名>`；源和目标都要在第 1 步备份里）。
   - **Markdown 规则文件**：直接按确认过的方案编辑和新建文件。
3. **封存**：`slim seal --backup <ID>`。
4. **核对**：`slim status --scan <第 1 步扫描存下的 json>`。
5. **重扫拿静态数**：再跑一次 `slim scan`（只读）。这时会立刻变的是「模型每轮能看到 N 个」、规则文件的字符数、各项设置的当前值；开局 token 实测和「日志实记」要等用户新开会话才变。

做完的标准：`seal` 列出的每个文件都在总清单里，`status` 输出里没有 `✗`。若出现 `✗`，表示有文件没备份就被改了，立刻原样告诉用户是哪个文件。

### 常用写盘命令格式

```bash
# 1. 备份（含要改的设置文件、规则文件、以及将要新建的规则文件路径）
slim backup --paths ~/.claude/settings.json ~/.claude/CLAUDE.md ~/.claude/按需-流程.md

# 2. 改 skill 状态（--state 取 off / manual / name / on）
slim skills --backup ID --state off    --scan <json> --group A --exclude 要留的名字
slim skills --backup ID --state manual --scan <json> --group C
slim skills --backup ID --state name   名字一 名字二
slim skills --agent agy --backup ID --state off --scan <json> --group A

# 3. 屏蔽或恢复工具
slim deny --backup ID --scan <json> --nums 3 5-8 --server notes
slim deny --backup ID mcp__notes__search NotebookEdit
slim deny --backup ID --remove Monitor

# 4. 改设置文件单个键或批量键
slim set --backup ID --file ~/.claude/settings.json --path '["autoCompactWindow"]' --value 500000
slim set --backup ID --file ~/.claude/settings.json --many <改动数组.json>
slim set --backup ID --file ~/.codex/config.toml --path '["model_auto_compact_token_limit"]' --value 500000
slim set --backup ID --file ~/.codex/config.toml --path '["model_context_window"]' --value 600000
slim set --backup ID --file ~/.codex/config.toml --path '["mcp_servers","playwright","enabled"]' --value false
slim set --backup ID --file ~/.codex/config.toml --path '["skills","config",{"path":"/绝对路径/SKILL.md"},"enabled"]' --value false
```

`--many` 的文件是一个 JSON 数组，每项形如 `{"path": [...], "value": ...}` 或 `{"path": [...], "delete": true}`，有一项被拒就整批不改。

`slim set` 拒绝时会说明原因（多行值、内联表、带注释的 JSON、手工排版的 JSON、CRLF 和 LF 混用、文件不是 UTF-8）：脚本保证不了目标键以外的字节不变时就不改。遇到这种拒绝，只读目标键附近的几行手动改，改动仍在备份保护内。

---

## 二、前后实测对比（让用户亲眼看到省了多少）

执行完告诉用户四件事：
1. 改了什么（用重扫前后的可见 skill 个数、规则文件字符数说明）；
2. 请他在**平时用的入口、平时干活的同一个目录**新开一个窗口，随便发一句普通话（比如「你好」，**别敲斜杠命令**），回来告诉你；
3. 备份留在本机 `~/.save-my-tokens/backups/`（提醒一句里面可能有设置文件的凭据拷贝，别同步上传到公开位置）；
4. 用几天要是觉得其中某一两项不顺手，新开窗口敲 `/save-my-tokens` 说一声就能单独改回来；想整批退回原样也可以。

用户新开会话说完话回来后，跑：

```bash
slim scan --json <系统临时目录>/save-my-tokens-after.json
slim compare --before <改前.json> --after <系统临时目录>/save-my-tokens-after.json --cwd <用户新开会话的目录>
```

（比 Antigravity 加 `--agent agy`；用户在特定入口测的可以加 `--entry <入口>`；需要指定任意两次会话直接比时用 `--before-id <会话ID前缀> --after-id <会话ID前缀>`。）把输出原样给用户看。

---

## 三、退回：优先支持「只改回某几项」，整批回滚兜底

用户过几天回来，多数情况是「大头都挺好，只想把某一个关掉的 Skill 或工具开回来，或者把某一段拆出去的规则恢复原样」。**先分清他是想改回某几项，还是想整批全部退回，不要上来就跑全盘扫描或整批回滚：**

### 情况 A：只想改回其中某一两项（其余改好的不动）

1. 先跑 `slim list`（只读）：它会列出历次备份的时间、涉及的文件，以及每一笔键值修改（旧值 → 新值）。
2. 跟用户确认要改回哪几项，然后只动那几项：
   - **开回某个 Skill、恢复某个工具、改回某个设置键**：照常新建一次小备份（`slim backup --paths <对应设置文件>`），用 `slim skills --state on <名字>`、`slim deny --remove <工具名>` 或 `slim set` 改回 `slim list` 里记着的旧值，最后 `slim seal`。
   - **单独还原某一份规则文件（或移走上次拆出来的新文件）**：直接用单路径还原命令：
     ```bash
     slim rollback --backup <上次的备份ID> --only <要还原的文件路径...>
     ```
     它只把点名的这几个路径还原成那次备份前的原样，同批次改好的 Skill、工具和其他设置全部保留不动。

### 情况 B：明确要求整批全部退回原样

用户明确说「上次改的全部退回原样」时，跑：

```bash
slim rollback --backup <ID>     # 不给 --backup 就退最近一次还没整批回滚过的备份
```

无论单文件还原还是整批回滚，若输出以 `停：` 开头，说明那些文件在上次改完之后又被别人动过，此时什么都没还原，脚本会打印规则文件的差异。把文件名和后来多出的改动告诉用户，由他决定要不要加 `--force`。加了 `--force` 后，被替换下来的版本会另存在输出写明的目录里，路径告诉用户让他自己打开对照（备份目录里的文件你不读）。
