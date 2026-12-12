> **新对话/新 agent 先读 [HANDOFF.md](HANDOFF.md)** —— 12 节看完就能接着干（现状、路径、函数对照、五道闸、13 个坑、下一步队列）。本篇是项目总述。

# qg-study · 情感课程知识库

从 `C:\网盘下载\情感课程合集`（866 文件 / 29.7 GB / 171 小时）整理出来的可学习、可检索、可交给 AI 用的知识库。

处理原则：**原话留档，判断留用，越界留档不留用。**

> 换新对话 / 换 agent 接手：先读 [`WORKLOG.md`](WORKLOG.md)（现状、决策、踩过的坑、下一步、一小时 checklist）。

## 从哪进

| 想干什么 | 打开 |
|---|---|
| 第一次读 | `notes/00_学习总览.md`（入口 + 十条结论 + 两条学习路径） |
| 坐下来通读 / 打印成 PDF | `book.html`（22 篇，左侧目录，Ctrl+P） |
| 看结构、按关键词跳 | `mindmap.html`（150 节点 / 16 分支，可搜索、缩放、折叠） |
| 手上有个具体局面 | skill `chat-reply-coach`（聊天里直接用），或 `python scripts/chains.py --text "<她的行为>"` |
| 检验自己会不会 | `notes/40_自测题库.md`（276 题） |
| 看真实对话 | `notes/20_真实聊天案例库.md`（29 段 / 9389 轮） |
| 先看 36 条手法怎么打、怎么破 | `notes/35_高阶手法库_详解.md`（逐条机制·步骤·原话·三档反应·被识破·今天版·风险）+ `kb/playbook.json` + `python scripts/lookup_playbook.py --text "…"` |

## 目录

```
notes/            人读：00 总览、10–30 主题、35 高阶手法库、40 题库、_merged/ 逐集深度稿
extracts/         证据层：130 篇逐集提取（六节，含逐字原话与失效点）
kb/               机器读：意图、权重、阶段、失误模式、判断链、案例索引
data/transcripts/ 全量转写 122 集 / 100.7h
data/ocr/         PDF 与长截图 OCR 结果
scripts/          建库与检索脚本
design/           iOS App 技术方案（第 3 项，待开工）
```

## 常用命令

```powershell
$py='C:\Users\CorniceCat\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'

& $py scripts\chains.py --text "她说今天太累了不想出门" --top 5   # 判断链：这种情况怎么处理
& $py scripts\retrieve.py --text "她说改天吧" --top 3              # 真实案例：谁遇到过
& $py scripts\retrieve.py --case case-012 --turns 80               # 看某段案例全文
& $py scripts\queue.py                                             # 覆盖状态
& $py scripts\status.py                                            # 一键体检：所有产物的真实数字
& $py scripts\lookup_playbook.py --text "她刚失恋，我陪她聊到凌晨"     # 36 条手法：这一局用哪条、第几步
& $py scripts\build_book.py                                        # 笔记改了以后重建手册
& $py scripts\build_mindmap.py                                     # 重建导图
& $py scripts\build_drills.py                                      # 重建题库
& $py scripts\build_reply_pairs.py                                 # 重建「她一句→他回一句」配对库（244 对）
& $py scripts\retrieve_pairs.py --text "我有点不想上班了" --anchors   # 检索相似局面 + 抽出她这句里能接住的实词
& $py scripts\local_chat.py --text "她：刚睡醒，头发乱成鸡窝" "她：我有点不想上班了"   # 贴一段聊天，出三条能发的（本地 7B）
```

## 数字

- 原始 866 文件 / 29.7 GB；去重后 **122 集 / 100.7 小时** 全部转写
- **130 篇**逐集提取 → **9 份**模块合并稿（15.6 万字）
- **7 篇**主题笔记（9.6 万字）、**312 题**自测（含 36 题手法运用）
- **1663 条**判断链（她 X → 他 Y → 因为 Z），**29 段**真实对话 / **9389 轮**
- **244 对**真实「她一句 → 他回一句」配对（`kb/reply_pairs.jsonl`）+ 抓手抽取 `scripts/retrieve_pairs.py`：贴她内容 40% → **90%**（50 条实测，见 `WORKLOG.md` 第 14 节）
- **36 条**高阶手法（技术档案）：详解 `notes/35_高阶手法库_详解.md` + 结构化 `kb/playbook.json`（机制／步骤／原话／三档反应／被识破／今天版／风险）+ 检索 `scripts/lookup_playbook.py`；旧「判死」版留档 `notes/_backup_35_红线与黑名单_详解.md`
