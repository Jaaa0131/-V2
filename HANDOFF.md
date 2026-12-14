# HANDOFF · qg-study

> **这是新对话的入口文件。** 读完这一篇就能直接干活；细节再去 `WORKLOG.md`（按时间的完整编年史，870+ 行）。
> 最后更新：**2026-12-14 23:59**（**暂停**：放弃手机本地 3B 作主路线，转「手机连电脑」或公用模型；见 §0.5 与 WORKLOG §19）

---

## 0. 一句话：这个项目在造什么

大王自用的 **iPhone App**。把她发来的一句话贴进去，App 给出三条能直接发出去的回复（稳 / 进 / 退 三档进攻性）。
除此之外的一切（笔记、书、思维导图、skill）都是为它服务的中间产物。

**唯一的验收标准**：贴一句真话进去，三条回复里有能直接发的。

## 0.5 暂停时的决定（2026-12-14 晚，先读这条）

- **原方案**：模型跑在手机本地（llama.cpp + Qwen2.5-3B q4 + GBNF）。跑通了、也出了包，但 3B 的「口语感 / 话题感」到顶——改提示词只能修硬伤（问句、兜底、噪声词），撬不动质量（实测见 WORKLOG §19）。
- **大王原话**：「暂停任务，整理日志，记录：放弃手机本地，转公用模型或手机连电脑」。
- **新主路线（二选一，未定）**：
  - **A 手机连电脑**：电脑跑 llama-server（7B 或更大），手机同 wifi 发 HTTP 取三条；电脑不在线回退本地 3B。要加：设置里「电脑地址」、手机 HTTP 客户端、超时回落。
  - **B 公用模型 API**：走公网（要 key、要联网）。
- 手机端那条本地链路**不删**，留作兜底；界面、知识库、规则引擎、生成链（Swift 与 Python 两套）全部保留可用。

---

## 1. 现在在哪（2026-12-14）

| 块 | 状态 | 证据 |
|---|---|---|
| 知识库 | ✅ 完成 | 122 集转写（100.7h）/ 1663 条判断链 / 29 段真实聊天 9389 轮 / 36 条高阶手法 326 触发词 / 312 题题库 / 20 类改写 597 条 |
| 规则引擎（Python 参考实现） | ✅ 完成 | `scripts/engine_ref.py`，五道闸全绿 |
| skill `chat-reply-coach` | ✅ 已装 | `C:\Users\CorniceCat\.dsh\skills\chat-reply-coach.md`，本会话可直接调用 |
| 本地推理（命令行） | ✅ 跑通并实测 | llama.cpp 1.1.0 + Qwen2.5-3B q4，按 grammar 出三键 JSON；`scripts/local_chat.py` |
| iOS 工程 | ✅ 首编通过，v1.7b 已推 | Swift 56 文件 7300+ 行；GitHub Actions 模拟器编译 + 26 项测试全绿；六道闸全 OK |
| 未签名 ipa | ✅ 手上有 v1.5（v1.7b 没等到） | `local\build\QGChatCoach-v1.5.ipa`，4,812,734 B，sha256 `3503ebfc…a2e0835c`（run 49294995738 / sha c754e47）。v1.7b（1ee8677）的 run 49326518570 停在 queue（macOS runner 排不到机器，不是编译失败） |
| **真机** | ✅ 已装 v1.5，界面进到微信形态 | 大王反馈：选人列表对了、截图气泡显示原图了；剩下的硬伤是**回复与分析的模型质量** |
| **模型路线** | ⏸ **暂停，待定** | 放弃手机本地 3B 作主路线 → 等大王选 A（连电脑）或 B（公用 API） |

**已验 / 未验要分清楚**：
- 已验：编译、26 项单测（79 条引擎 fixtures 对拍、12 条检索金标准、提示词预算、输出校验、few-shot 开关）、
  GBNF 两条语法能被真 llama-server 解析、PromptText 与 Python 侧常量逐字一致。
- 未验：**手机上 3B 实际吐出什么**。模拟器跑不了 2GB 模型，这一段只能真机看。

---

## 2. 新对话第一分钟：照抄这三条

```bash
cd C:/Users/CorniceCat/Documents/deepseek-harness/default-workspace/qg-study
P="C:/Users/CorniceCat/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe"

"$P" scripts/status.py        # 六道闸必须全 OK；任何一条红了先修它，别往下做
```

```bash
# 取最新 ipa（本机读不到 Actions artifact API，产物走 ipa 分支）
G=local/git/cmd/git.exe
export GIT_SSH_COMMAND='ssh -i "local/ssh/id_ed25519" -o UserKnownHostsFile="local/ssh/known_hosts" -o BatchMode=yes'
"$G" fetch -q origin ipa:ipa --force && "$G" show ipa:commit-meta.txt
"$G" show ipa:QGChatCoach-unsigned.ipa > local/build/QGChatCoach-unsigned.ipa
```

```bash
# 命令行走一遍生成链路（3B，单句，看手感而不是看指标）
"$P" scripts/local_chat.py --file local/chats/probe_1201.txt --model phone --anchor 3 --rag 3
```

**长任务必须 `-u` + 重定向到文件再 `tail`**。管道接 `tail`/`grep` 会全缓冲，看起来像卡死（这条坑 12-12 白等过 54 分钟）。

---

## 3. 目录地图

```
qg-study/
├── HANDOFF.md                 ← 你正在读的（入口）
├── WORKLOG.md                 ← 编年史，800+ 行，按时间倒查用
├── README.md                  ← 给外人看的一句话
├── book.html / mindmap.html   ← 学习资料交付物（22 篇 / 17 分支 150 节点）
├── 01_课程地图.md / 02_逐集覆盖表.md
├── notes/                     ← 四层笔记（总览 / 主题 / 逐集 _merged / 题库）
│   └── _archive/              ← 旧版留档
├── kb/                        ← 机器层数据（App 直接吃的那批）
├── data/                      ← transcripts 132 / extracts 130 / eval_set / eval 结果
├── design/                    ← iOS 方案 spec、mockup、poc
├── scripts/                   ← 全部 Python 脚本（见 §4）；scratch/ 是历史一次性探针
├── app/QGChatCoach/           ← iOS 工程（SwiftUI + xcodegen + llama.xcframework）
│   ├── Sources/App/           ← ChatStore（界面唯一状态源）/ AppState / QLog
│   ├── Sources/Domain/        ← Models / Rules / Retrieval / Prompting / Profile / Import
│   ├── Sources/Inference/     ← LlamaCppEngine（真 llama API）/ MockEngine / ModelManager
│   ├── Sources/UI/            ← RootView 四 tab + 消息 / 对话 / 资料 / 八类 / 发现 / 导入 / 表情包 / 设置
│   ├── Tests/（3 个 test 文件 + Fixtures/）
│   ├── Resources/{kb/, Info.plist}
│   ├── project.yml             ← 工程定义的唯一真源（pgbproj 由 xcodegen 生成）
│   └── Frameworks/             ← llama.xcframework（CI 产出，本地不提交）
├── .github/workflows/ios.yml  ← 4 个 job：闸门 / 框架 / 单测 / ipa（ipa 只在 dispatch 或提交信息带 [ipa] 时跑）
└── local/                     ← 全被 .gitignore 忽略：git、ssh key、模型、ipa、评测日志
```

**v1.3 界面的四个 tab**（大王 2026-12-13 定的微信形态）：`消息`（列表 → 对话页，底部输入栏「输入框 + ＋」，
＋ 面板挂在输入栏**下方**）· `通讯录`（= 女生档案）· `发现`（破冰与开场助手）· `设置`。
女生分类显示成 **八类 · ABCD · 阶段** 三个字段（八类可点开二级页看含义）。分类数据在 `kb/kb_classify.json`。

**哪些进仓库 / 哪些不进**：源码、知识库、提示词、CI 进；模型（2–4GB）、llama.cpp 预编译、`.xcodeproj`
（生成物）、ipa、日志不进。`local/` 一律本机。

> 注意 `.gitignore` 里那条 `/models/` 不能写成 `models/` —— Windows 不区分大小写，
> 会把 `Sources/Domain/Models/` 整块忽略掉，CI 报一堆 `cannot find type Turn in scope`（12-12 踩过）。

---

## 4. 脚本清单：常用的十几个，其余都是一次性

| 脚本 | 干什么 |
|---|---|
| `status.py` | 总自检：六道闸 + 产物数字，**开工第一条命令** |
| `engine_ref.py` | 规则引擎 Python 参考实现（Swift 侧的对照物，25KB，别改语义） |
| `gen_pipeline.py` | 生成链路：拼提示词 → 调模型 → 校验 → 重写 → 兜底；CLI 与 App 契约的来源 |
| `render_prompt.py` | 出提示词（RULES/SYSTEM 常量在这里，Swift `PromptText` 必须逐字对齐） |
| `local_chat.py` | 命令行手感测试（`--file` / `--text`），产物落 `local/chats/<时间>.md` |
| `run_local_eval.py` | 跑评测集（全 50 条；3B 约 15 分钟），出净贴率/复读/软问句 |
| `eval_generation.py` | 自动判分（贴不贴、复读、软问句、三档趋同） |
| `check_pipeline_parity.py` | 闸门：Swift 与 Python 的常量/行为对拍 |
| `check_swift_constants.py` | 闸门：`PromptText.swift` 与 `render_prompt.py` 逐字一致 |
| `check_budget.py` | 闸门：提示词 token 预算表 |
| `audit_swift.py` / `lint_swift_symbols.py` | 闸门：Swift 符号/引用自检（没有 Xcode 也能查结构） |
| `build_app_kb.py` | 把 `kb/` 裁成 App 用的 8 份，落 `app/QGChatCoach/Resources/kb/` |
| `retrieve.py` / `retrieve_pairs.py` | 三腿检索（判断链 / 真实案例 / 改写对） |
| `ci_push_log.sh` / `ci_push_ipa.sh` | CI 日志与产物回传（走 git 分支，绕开 Actions API） |
| `handoff.py` / `check_handoff.py` | §5 那五组函数的可跑实现 + 自检（18 条断言，改了要一起改） |

其余（`fix_*.py` `qc_*.py` `patch_*.py` `_*.py`）都是历史一次性脚本，已挪到 `scripts/scratch/`，别当入口用。

---

## 5. 生成链路：Python 与 Swift 的函数级对照

这条链是项目的心脏。**改一边必须改另一边**，`check_pipeline_parity.py` 会拦。

| 环节 | Python（`gen_pipeline.py`） | Swift |
|---|---|---|
| 提示词拼装 | `build_prompt()` + `PromptText.system/rules` | `PromptAssembler.build()` / `PromptText.swift` |
| 模型调用 | llama-server HTTP，grammar 锁三键 | `LlamaCppEngine.generate()`，`llama_sampler_init_grammar` |
| 输出校验 | `validate()`：三键齐全 / 非空 / 长度 / 未知实体 | `OutputValidator` |
| 重写（单键） | `repair()` → `{"reply"}` + 单键 grammar | `GenerationPipeline.repair` |
| 规则兜底 | `RULE_FALLBACK` 15 条 | `GenerationPipeline` 内同名逻辑 |
| 度量 | `eval_generation.py` | `ReplyMetrics.swift` |
| 检索 | `retrieve.py` BM25 / anchor | `BM25Index` / `AnchorExtractor` / `ReplyPairSearch` |

**契约**：主生成只能出 `{"steady":"…","push":"…","pull_back":"…"}`；重写只能出 `{"reply":"…"}`。
**grammar 必须跟提示词一致** —— 提示词要单键、解码器逼三键，输出会退化成乱码
（12-12 就这么废掉 119 次重写：`她委屈哭了呢。'}ofirefoxuserchema={`）。

**上面这些函数的可跑实现**：`scripts/handoff.py`（自包含、无依赖、20 分钟读完）；
`python scripts/check_handoff.py` 必须 **18/18**，改实现不改它 = 文档开始撒谎。

---

## 6. 关键决策（为什么是这样，别再回头改）

| 决策 | 理由 |
|---|---|
| 手机档锁 **Qwen2.5-3B q4_K_M** | 11.6s/条，格式 100%；7B 更快感但 24–30s/条，手机上不划算 |
| **否决 Qwen3-4B** | 关思考后写第三人称叙述（「她现在在吃饭」），36s/条，别再试 |
| 格式靠 **GBNF grammar 硬锁**，不靠提示词自觉 | 3B 靠提示词守格式的成功率不够；语法层锁死是确定性的 |
| 三档靠**分档提示 + 温度 0.5**，不靠加禁止项 | 往 RULES 里堆「禁问句/不许围同一个词」会把回复压到 7–8 字，贴率反降 |
| 重写走**单键** `{"reply"}` | 重写只需要一句更好的话；三键重写会互相打架 |
| `<read>` 思维链外化**已回退** | 负优化：万能句从 4 处涨到 10 处 |
| 不上 `--jinja` | 3B 慢 3–5 倍，50 条跑 54 分钟不结束 |
| 评测只认**全 50 条** | 20 条时 steady 在 65–95 摆动，选型会被骗 |
| 首编走 **GitHub Actions** | 本机无 macOS |
| **12-14：放弃手机本地 3B 作主路线** | 3B 改提示词只能修硬伤（问句/兜底/噪声词），口语感与话题感到顶；转向「手机连电脑（7B+）」或「公用模型 API」（大王原话） |

---

## 7. 数据契约（写代码前必读）

**`kb/` 里进 App 的 8 份**（由 `build_app_kb.py` 裁出，落 `Resources/kb/`）：
`rules.json`（意图/信号）、`signal_weights.json`、`stages.json`（阶段）、`failure_modes.json`（失误）、
`case_index.json` + `cases.jsonl`（29 段真实聊天）、`reply_index.json`（改写对 + BM25 倒排）、`build_meta.json`（版本戳）。

**只在 Python 侧用、不进 App 的**：`chains.jsonl` / `chain_index.json`（1663 条判断链）、`playbook.json`（36 条手法）、
`eval_set.json`（50 条评测）、`kb_*.json`（模块知识）。

**Bundle 查找**：`BundleResource.url()` 先查根目录，再查 `kb/` 子目录，并在 main/allBundles/allFrameworks
里依次尝试 —— 所以工程把资源当 folder reference 还是 group 都不会炸。

**模型落地**：`Application Support/Models/*.gguf`，`isExcludedFromBackup = true`；
`ModelManager.load()` 先按 `sizeGB × 1.35` 比 `os_proc_available_memory()`，不够就降档；进后台立即 unload。

---

## 8. 五道闸（CI 与本机同一套）

```bash
"$P" scripts/check_pipeline_parity.py     # Swift ↔ Python 行为对拍
"$P" scripts/check_swift_constants.py     # PromptText 与 render_prompt 逐字一致
"$P" scripts/check_budget.py              # 提示词 token 预算
"$P" scripts/audit_swift.py               # Swift 符号/引用结构自检
"$P" scripts/lint_swift_symbols.py        # 符号未定义/未使用
"$P" scripts/gen_engine_fixtures.py --check   # 79 条引擎 fixtures 没和源码脱钩
```

`status.py` 会把它们一起跑。CI 的 `python-gates` job 也是这套 —— 本机绿、CI 才可能绿。

---

## 9. 坑（踩过的，按代价排序）

**编译/工程类**
1. `.gitignore` 的 `models/` 会吃掉 `Sources/Domain/Models/`（Windows 不区分大小写）→ 写 `/models/`。
2. xcodegen 2.49 会**静默吃掉** `resources:`，资源根本进不了 bundle → 用 `sources: - path: … / buildPhase: resources / type: folder`。
3. `LlamaCppEngine` 里不能写 `mparams.use_mmap` —— 新版 llama.cpp 换成了 `load_mode` 枚举，硬编译错。
4. `LLMEngine` 的 ChatML 尾巴 `/no_think` 只喂 Qwen3；喂 Qwen2.5 就是往正文里塞噪声（已按文件名判断）。
5. 中文文件别用 PowerShell `Get-Content | -replace | Set-Content` 回写：会写成 GBK 并吃行尾，`ios.yml` 因此变成乱码 + `ScannerError`。中文一律用 write/edit 工具。

**CI/流程类**

6. `ci_push_log.sh` 用孤儿提交推 `ci-logs` 会被判 non-fast-forward（job 30 秒红、分支上什么都没有）→ fetch 后在 `FETCH_HEAD` 上开分支。
7. 临时 `git init` 的仓库**没有凭据**：`actions/checkout` 的 token 在 `http.https://github.com/.extraheader` 里，要把这段 config 搬过去。
8. 脚本 `cd` 到临时目录后，相对路径参数会失效（`cp: app/…ipa: No such file`）→ 参数先转绝对。
9. 本机读不到 Actions artifact API，产物只能走分支（日志 → `ci-logs`，ipa → `ipa`）。
10. 取二进制别用 PowerShell `>` 重定向（会改字节）：用 `cmd /c "git show … > file"`，取完对 sha256。

**评测/模型类**

11. 长任务别接 `| tail`（全缓冲，像卡死），用 `-u` + 文件重定向。
12. 20 条评测会骗人，只认全 50 条。
13. 别往 RULES 堆禁止项；别用 4B；别上 `--jinja`。

---

## 10. 下一步队列（**暂停后重排 12-14：先定模型路线**）

| 优先级 | 任务 | 验收 |
|---|---|---|
| **P0** | **等大王定模型路线**：A 手机连电脑（电脑 llama-server + 7B，手机同 wifi 取三条）/ B 公用模型 API | 一句话选定 |
| **P0（A 落地则做）** | 手机端接电脑：设置里加「电脑地址」（`http://<内网IP>:<端口>`）、HTTP 客户端（`/v1/chat/completions`、`response_format: json_schema`）、超时与回落本地 3B；电脑侧用 `local\bin\mingw64\bin\llama-server.exe -m <7B.gguf> -c 4096 --port 8080` | 手机上贴一句 3–5 秒出三条；关掉电脑自动回落本地 3B |
| **P0（B 落地则做）** | 同上的客户端，目标是公网 base_url + key；key 存 Keychain，不进仓库 | 同上 |
| P1 | 资料页 AI 分析卡接真数据（现在写死） | 卡里的性格/兴趣/雷区来自真实对话与朋友圈，可手动纠正 |
| P1 | 表情包：导入界面已有，AI 自动挑还没接 | 候选里能出表情包且情绪对得上 |
| P1 | 回复质量评测集（50 条真实对话，人工判「能直接发」）：换模型后要重测 | 7B/云端的「可直接发」比例明显高于 3B（3B 基线 push 档 0.42） |
| P2 | 导入识别精度：拿真实截图跑一遍 | 多图拼接顺序正确、她说/我说不串 |
| P2 | 联网找表情包 | 独立任务，别混进主链 |
| P3 | 签名与发布化（真有账号再说） | — |

---

## 11. 资源位置（都在 `local/`，不进仓库）

```
local/git/cmd/git.exe          便携 git（本机没装 git）
local/ssh/id_ed25519           GitHub 部署 key（仓库 git@github.com:Jaaa0131/-V2.git）
local/models/qwen2.5-3b-instruct-q4_k_m.gguf   1.96GB ← 手机档用这个
local/models/qwen2.5-7b-instruct-q4_k_m-0000{1,2}-of-00002.gguf  4.36GB
local/models/Qwen3-4B-Q4_K_M.gguf              2.33GB（已否决，留着别用）
local/build/QGChatCoach-v1.3.ipa            最新产物（从 ipa 分支取，4,756,468 B）
local/build/QGChatCoach-unsigned.ipa        旧版（4.19MB，plist 缺键，别再用）
local/gh_token.txt                          GitHub token（细粒度 + 经典，写权限都不够，留着只读用）
local/_v10.log / local/chats/                   评测与手感记录
```

**环境**：i5-12400F / 16GB / RTX 4060 Ti 8GB / Windows。Python 用上面那条 `.dsh` 运行时路径。
**网络/CI**：`api.github.com` 可通但写入一律 403（token 无 contents write），push 走 SSH（`git@github.com:Jaaa0131/-V2.git`）；
触发 CI 后日志读 `ci-logs` 分支、ipa 读 `ipa` 分支。仓库自 12-13 转 public 后 Actions 才恢复（此前是账单拦截，annotations 会写明）。
**CI 花钱口径**：macOS 按 10 倍计。`llama-xcframework` 每次跑但命中缓存只花 1–2 分钟；
`ipa` 只在 `workflow_dispatch` 或提交信息带 `[ipa]` 时跑；`push.paths` 只认 `app/**` `scripts/**` `kb/case_index.json` `ios.yml`
（空提交不会触发）。

---

## 12. 禁区（别做什么）

- 别再把「知识库/书/思维导图」当主线，那三块已经交付。
- 别再拿 4B 试；别再往提示词里堆禁止项；别让 20 条评测决定选型。
- 别在 Swift 和 Python 只改一边就提交 —— 闸门会红，且线上行为分叉。
- 别把 `local/` 的东西（模型、key、ipa）提交进仓库。
- 别为了「更专业」在回复里塞一堆技术细节：大王要的是三条能发的话。
