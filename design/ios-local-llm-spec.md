# iOS 本地模型聊天教练 App — 选型与架构方案

> 目标：iPhone 上完全离线跑「她的状态 → 意图 → 兴趣分 → 阶段 → 三条回复 → 下一步/禁忌 → 失误预警」。
> 基准机型 iPhone 15 Pro（A17 Pro / 8GB），降级覆盖 6GB（iPhone 14/15 标准版）与 4GB（iPhone 11/12 及更早）。
> 侧载自用，不上架。
> **数字标签约定**：〔官方〕厂商标称/官方文档；〔实测〕他人实机测量（附来源与可信度）；〔估算〕本方案推算（给公式）；〔社区〕社区单点，可信度中低。

---

## 0. 结论先行（TL;DR）

| 决策 | 结果 |
|---|---|
| 推理引擎 | **llama.cpp（GGUF, Metal, mmap）** — 通过 Swift Package 引入，唯一同时满足「4bit 量化 + 可控上下文 + 内存映射 + 侧载零签名」的路线 |
| 主模型 | **Qwen3-4B-Instruct-2507，Q4_K_M，2.5GB**〔官方仓库体积〕，Apache-2.0，非思考模式 |
| 尺寸上限 | **手机止步 4B（7B 会被 jetsam 杀，14B 连全机 RAM 都不够）；14B 只走 Mac 本地或云端 API**。档位×设备矩阵见 §2.4 |
| 备选 | Qwen3-1.7B（Q4 1.4GB）作为 4GB 老机与过热降级档；Llama-3.2-3B 作对照 |
| 淘汰 | Gemma-3n-E2B/E4B（GGUF q4_K_M 分别 **7.8GB / 9.8GB**，8GB 机器装不下）；Qwen2.5-3B（Qwen Research License，非 Apache）；Apple Foundation Models（上下文硬上限 **4096 token/会话**〔官方〕且不能换模型）；Core AI 自定义模型（需 **iOS 27 / Xcode 27**〔官方〕） |
| 上下文 | 默认 **4096 token**（8GB 机型可开 8192），KV cache 用 `q8_0` |
| 分工 | 意图/打分/阶段/失误/检索 **全部规则化**（纯 Swift，0 模型调用）；模型只负责「三条回复 + 一句状态解释」 |
| 耗时结构 | **TTFT 由 prefill 定**（实测 prompt 490–880 token → 6–10s〔估算〕，开 KV 前缀复用降到 1–3s）；**总时长由 decode 定**（200 token @ 12 tok/s ≈ 16s，所以输出硬上限 200 token）。详见 §10.4 |

---

## 1. 本地推理引擎对比（2026 年底现状）

| 维度 | llama.cpp (GGUF) | MLX Swift | Core ML (.mlpackage) | Apple Foundation Models | Core AI + Foundation Models 自定义模型 |
|---|---|---|---|---|---|
| **集成难度** | 低。Swift Package 封装（如 `pgorzelany/swift-llama-cpp` 已把 llama.cpp `b11960` 打成 XCFramework，SwiftPM 校验 SHA256）〔社区/GitHub〕 | 低-中。`mlx-swift-lm` 提供 `MLXLLM` 库，`LLMEval` 示例 iOS/macOS 双端〔官方仓库〕 | 高。要 coremltools 转换 + 导出 stateful KV + 每模型手写 Swift 前处理；LLM 侧基本是「一个模型一套工程」〔估算，基于转换链路复杂度〕 | 极低。`LanguageModelSession` 三行起 | 中-高。`uv run coreai.llm.export HF_ID --platform iOS` 导出 `.aimodel`，再 `CoreAILanguageModel(resourcesAt:)` 塞进 `LanguageModelSession`〔官方〕 |
| **内存占用** | 权重 mmap，RSS≈权重+KV；可只映射部分页 | 权重常驻 unified memory，无 mmap 优势 | 权重常驻，ANE 侧有额外编译缓存 | 系统进程持有，App 侧几乎不计费（最大优势） | 同 Core ML 量级 |
| **首 token 延迟** | prefill 主导，1000 token 前缀约 6–12s（A17 Pro，4B Q4）〔估算〕 | 与 llama.cpp 同量级，Metal 后端略快/略慢取决于 kernel | ANE 上 prefill 快但 decode 不一定快；转换成本高 | 首 token 通常 <1s〔估算，Apple 侧预热模型常驻〕 | 取决于导出后端（GPU/ANE） |
| **decode 速度** | 见 §4 表，4B Q4 ≈ 10–14 tok/s〔估算〕 | 4bit 下与 llama.cpp ±20%〔估算〕 | 视模型而定，量化 kernel 不如 GGML 成熟 | 未公开数值，体感接近 20–30 tok/s〔社区，未验证〕 | 未知，需实测 |
| **量化支持** | 最好：Q2–Q8、K-quants、IQ 系列、KV cache 量化（`q8_0`/`q4_0`） | 4bit / 8bit / 6bit（MLX 社区量化） | 4bit palettization / weight compression（coremltools） | 不可控（系统模型） | 由导出预设决定 |
| **上下文上限** | 设多少吃多少（受内存限制），本项目定 4096/8192 | 同 | 受导出时固定 shape 限制，改上下文要重导 | **4096 token / session**〔官方 TN3193〕 | 由导出决定 |
| **额外签名** | 无。纯静态库 + 模型文件，走普通 App 签名 | 无（`mlx-swift` 是 SwiftPM 依赖）〔官方〕 | 无，但要保证 `.mlpackage` 编译进 bundle | 不需要 entitlement，但**要求设备支持 Apple Intelligence**〔官方〕 | 需 `com.apple.developer.private-cloud-compute`（仅 PCC 场景）；本地模型不需 |
| **本项目适配度** | ★★★★★ | ★★★☆（生态比 llama.cpp 窄，GGUF 生态用不上） | ★★（工程成本 >> 收益） | ★★（不能换模型、上下文太小、无法注入 1MB 知识库） | ★（iOS 27 才有，2026-12 不可用） |

**关键官方事实（决定淘汰）**

1. Apple 的端上模型**每个 session 只有 4096 token**，且超限直接抛 `.exceededContextWindowSize`，只能新建 session 并靠摘要传递状态〔官方 TN3193，2026-03-31 修订〕。中文按「约 1 字 = 1 token」计〔官方同页〕— 4096 token ≈ 4096 汉字，装不下「系统提示 + 知识库片段 + 聊天记录 + 三条回复」还想留余量。
2. 端上模型不可替换、不可微调、风格控制只能靠 instructions；对「稳/进/退 三条不同进攻性」这种强格式要求，Apple 模型会漂。
3. Core AI 自定义模型路径要 **macOS 27 / iOS 27 / Xcode 27**〔官方文档原文〕，现在（iOS 26）不能用；但它是 2027 年最值得迁移的方向，架构上把 `LLMEngine` 抽成 protocol 即可平滑切换。

**为什么最终选 llama.cpp**：GGUF 生态（Qwen3 官方就有 GGUF）、mmap 让 2.5GB 权重不一次性进 RSS、KV cache 可量化、上下文自由、纯静态库对侧载最友好。

---

## 2. 模型候选对比

### 2.1 体积（4bit / 8bit 实际文件）

| 模型 | 参数量 | Q4_K_M | Q8_0 | 许可证 | 备注 |
|---|---|---|---|---|---|
| **Qwen3-4B-Instruct-2507** | 4.0B | **2.5GB** | 4.3GB | **Apache-2.0**〔官方 Qwen3 README〕 | 非思考模式，官方 registry 标 256K 上下文〔官方 ollama tags〕 |
| Qwen3-1.7B | 1.7B | 1.4GB | 2.2GB | Apache-2.0 | 降级档 |
| Qwen2.5-3B-Instruct | 3.09B | 1.9GB | 3.2GB | **Qwen Research License**（3B/72B 例外）〔官方 ollama 页面明确写出〕 | 体积最优，但许可证不干净 → 淘汰 |
| Llama-3.2-3B-Instruct | 3.2B | ~2.0GB〔社区〕 | ~3.4GB〔估算〕 | Llama 3.2 Community License | 中文明显弱于 Qwen3，作对照 |
| Gemma-3n-E2B-it | 5B 总/2B 有效 | **7.8GB** | 6.9GB | Gemma Terms | PLE 嵌入表不量化 → GGUF 形态装不下 |
| Gemma-3n-E4B-it | 8B 总/4B 有效 | **9.8GB** | 9.5GB | Gemma Terms | 同上，8GB 机器直接排除 |
| Phi-4-mini | 3.8B | ~2.5GB〔估算〕 | ~4.2GB〔估算〕 | MIT | 中文一般，长上下文好 |

> 体积来源：`ollama.com/library/qwen3/tags`、`/qwen2.5:3b`、`/gemma3n/tags`（官方 registry 元数据，含 `parameters` 与 `quantization` 字段）。Gemma-3n 的 q4_K_M 比 q8_0 还大，是 Ollama 打包时保留高精度嵌入层的已知现象 — 这本身就是「GGUF 路线上 Gemma-3n 不可用」的证据。

### 2.2 速度（iPhone 15 Pro / A17 Pro）

**唯一可引用的社区整表**（来源 `Life-Ambassadors-International/GAIA-iOS-Autonomous-AI` README，标称 iPhone 14 Pro、llama.cpp+Metal、Q4_K_M）〔社区，可信度中低 — 单一来源，数值内部不一致〕：

| 模型 | 体积 | tok/s | 进程内存 |
|---|---|---|---|
| TinyLlama 1.1B | 600MB | ~45 | 1.2GB |
| Phi-3 Mini 3.8B | 2.2GB | ~22 | 3.5GB |
| Llama 3.2 3B | 2.0GB | ~18 | 3.2GB |

**不信单点，用带宽模型自己算**（decode 是内存带宽受限）：

```
tok/s ≈ (有效带宽 GB/s) / (权重体积 GB)
```

从上面 3B/2.0GB→18 tok/s 反推，A17 Pro 的**有效**带宽约 36 GB/s〔估算〕。按 33 GB/s 保守取值：

| 模型 | 体积 | decode〔估算〕 | prefill〔估算〕 | 4K 上下文总内存〔估算〕 |
|---|---|---|---|---|
| Qwen3-4B Q4_K_M | 2.5GB | **10–14 tok/s** | 70–120 tok/s → 1000 token 前缀 8–14s | 2.5 + 0.30(KV q8) + 0.35 ≈ **3.15GB** |
| Qwen3-4B Q8_0 | 4.3GB | 6–8 tok/s | 40–70 | ≈ 4.95GB → 8GB 机器也别想 |
| Qwen3-1.7B Q4 | 1.4GB | 18–24 tok/s | 150–250 → 1000 token 前缀 4–7s | ≈ 2.0GB |
| Qwen2.5-3B Q4 | 1.9GB | 14–18 tok/s | 90–150 | ≈ 2.5GB |
| Llama-3.2-3B Q4 | 2.0GB | 13–17 tok/s | 85–140 | ≈ 2.6GB |
| Gemma-3n-E2B q4 | 7.8GB | 4–5 tok/s | — | **装不下** |

KV cache 算法（Qwen3-4B：36 层 / 8 KV heads / head_dim 128）：

```
每 token KV = 2 × 8 × 128 × 2B = 4KB/层 → ×36 层 ≈ 147KB/token (fp16)
4096 ctx → 604MB (fp16)；q8_0 → 302MB；q4_0 → 151MB
```

→ **必须开 KV 量化**，否则 4K 上下文光 KV 就吃掉 0.6GB。llama.cpp 用 `--cache-type-k q8_0 --cache-type-v q8_0` 等价参数。

### 2.3 推荐表

| 档位 | 主推 | 理由 | 备选 / 降级 |
|---|---|---|---|
| **8GB（iPhone 15 Pro 起）** | Qwen3-4B-Instruct-2507 Q4_K_M（2.5GB，ctx 4096，KV q8） | 中文指令跟随 & 口语化是 4B 档最强；Apache-2.0；非思考模式不会吐 `think` 块污染回复；256K 原生上下文让「长聊天记录」有余量 | Qwen3-1.7B Q4（热/低电时切） |
| **6GB（iPhone 14/15 标准版）** | Qwen3-1.7B Q4（1.4GB，ctx 3072） | 4B 2.5GB + KV 在 6GB 机型上逼近 jetsam 红线，风险 > 收益 | 折中：Qwen3-4B + ctx 2048 + 只喂 8 轮 |
| **4GB（老机）** | 纯规则模式（不加载模型） | 4GB 机型单 App 上限约 2GB 量级〔估算〕，模型 + 系统开销必被杀 | 可选 Qwen3-0.6B Q4（523MB）做「润色」，不承担生成 |

**淘汰理由汇总**

- **Gemma-3n E2B/E4B**：GGUF 形态 7.8/9.8GB，8GB 机器连加载都过不去；Google 的移动端 `.litertlm` 路线要另接 LiteRT/MediaPipe 引擎，等于同时维护两套推理栈。
- **Qwen2.5-3B**：体积最讨喜（1.9GB），但 3B 是 **Qwen Research License** 例外，分发/商用受限；且 Qwen3-4B 在指令跟随与中文口语上更强，2.5GB vs 1.9GB 的差距可以接受。
- **Llama-3.2-3B**：中文俚语与「话术改写」明显弱（社区普遍反馈），只留作 A/B 对照。
- **Phi-4-mini**：MIT 干净、推理强，但中文口语不自然，做聊天教练不合适。
- **Apple Foundation Models**：不能换模型 + 4096 token 上限 + 无法注入 1MB 知识库，只能当「兜底生成器」，不是主引擎。

### 2.4 档位 × 设备矩阵（为什么 7B/14B 不在手机候选）

Q4_K_M 权重体积决定一切：8GB iPhone 上单 App 可用内存约 **3–3.5GB**〔估算，jetsam 水位随系统版本浮动〕，权重 + KV + 运行时超过它就被系统直接杀掉，没有「慢一点也能跑」这种中间态。

| 档位 | Q4_K_M 权重 | 8GB iPhone | 12–16GB 安卓旗舰 | Mac 16GB | 说明 |
|---|---|---|---|---|---|
| 1.7B | 1.4GB | ✅ 4GB 机型也能跑 | ✅ | ✅ | 降级档 / 过热降频档 |
| 3B | 2.0GB | ✅ 本项目当前实测档 | ✅ | ✅ | 手机基线，见 §2.2 |
| 4B（主模型） | 2.5GB | ✅ 上限附近，靠 mmap 撑 | ✅ | ✅ | 主推，ctx 4096 + KV q8 ≈ 3.15GB |
| 7B | 4.0GB | ❌ 超 jetsam 水位，必被杀 | ⚠️ 能跑，5–8 tok/s | ✅ | 只在 Mac 上做「质量上限」对照 |
| 14B | **8.4–9.0GB** | ❌ 全机 RAM 都不够 | ❌ 硬件上限，跑不动 | ⚠️ 能跑 15–25 tok/s | **只在 Mac 本地 / 云端 API** |

结论：**换 14B 提升质量这件事，只对「电脑端」和「云端」成立，对手机不成立。** 手机端要提升，走的是另一条路 —— 检索 + 抓手 + 提示词约束（本项目主线），以及把 3B/4B 的上下文喂瘦（§2.5）。

云端升级（可选开关）的定位：手机本机出草稿，用户自己填 API key 时把「她这句话 + 检索到的 3 条案例 + 手法」发给远端 14B/32B 级模型重写。**必须默认关闭**，key 只存 Keychain，且不许把完整聊天记录外传（只发当前这一条 + 摘要）。

### 2.5 手机端延迟账（决定 UX 能不能成立）

本机实测（`scripts/run_local_eval.py`，8 线程 CPU，非 GPU）：7B Q4 单条 **26–39s**，3B Q4 单条 **16–19s**，其中 prompt 约 1900 汉字（anchor3 开启后 50 条里最长 1918 字）。手机不会更快多少，因为瓶颈同样是「吃 prompt」：

```
单次生成的耗时 ≈ prompt_token / prefill_rate + output_token / decode_rate
A17 Pro（4B Q4，§2.2 估算）：prefill 70–120 tok/s，decode 10–14 tok/s
1900 token 前缀 → 16–27s；三条回复≈120 token → 9–12s
⇒ 一次出三档 ≈ 25–40s（与 PC 实测同量级）
```

**这个数直接判死当前形态**：用户等她回消息只有 10–30 秒耐心。三招，按优先级：

1. **前缀缓存（收益最大）**：`system` + 手法层 + 检索规则是固定段（约 1000–1100 汉字），llama.cpp 的 KV 前缀复用能把它只算一次。每轮真正要新算的只有「关系档案 + 她这句话」（≈400 汉字）→ prefill 4–6s，总耗时压到 **12–18s**。工程上必须：固定段一字不差、放在最前、每轮不清空 KV。
2. **修复只重写失败的那一档**：现在是「三档里谁贴不上就重写谁」，已经是单档重写；不要退化成「失败就三档重来」（那就翻倍）。
3. **prompt 瘦身到 1200 字**：把手法层从「17 条全列」压成「按 intent 取 1 条 + 一句总纲」（`design/` 里已记 17/50 条超 620 预算，max 663 → 压到 1 条后约 400）。抓手 3 条、案例 3 条是下限，别再砍。

验收口径：Mac 基线（§7.1）实测单条 **≤15s** 才算过；超过就回到第 3 招压 prompt，而不是加模型。

> 口径说明：本章的延迟数来自 `scripts/run_local_eval.py` 在 **Qwen2.5-3B / 7B Q4_K_M** 上的实测（本机 `local/models` 目前只有这两个）。手机主模型 Qwen3-4B 尚未下载，4B 的最终确认要在 §7.1 Mac 基线上补一次同批实测；体积/带宽推算见 §2.2，结论方向不变（4B ≈ 3B 的 1.25 倍耗时）。


---

## 3. 上下文与提示词预算

### 3.1 两套预算（token ≈ 汉字数）

**Profile A — 4096 ctx（默认，8GB 与 6GB 都跑这套）**

| 区块 | token | 说明 |
|---|---|---|
| 系统提示（角色 + 输出契约） | 280 | 硬约束：只输出回复，不复述记录，不编造她说过的话 |
| 规则命中摘要（意图/阶段/分数/信号） | 140 | 只注入**命中的**意图 2 类、阶段 1 个、信号 5 条，不整表注入 |
| 案例片段（2 段 × 200） | 400 | 从 BM25 top1 案例里取最相似的 6 轮窗口 |
| 失误预警（3 条 × 55） | 165 | 只注入被关键词触发的 FM |
| 用户聊天记录 | 900 | 最近 16–20 轮原文，按轮截断 |
| 少样本示例（2 组，稳/进） | 260 | 直接取真实案例原句，不用课程台词 |
| 输出预留 | 700 | 三条回复 + 一句状态，约 250–450 token，留一倍余量 |
| 模板/分隔符开销 | ~90 | |
| **合计** | **~2935** | 余量 ~1160 token 给长记录或格式漂移 |

**Profile B — 8192 ctx（仅 8GB，用户手动开「长对话模式」）**

用户记录 900→2600，案例片段 400→600，输出 700→900，其余不变 ≈ 4750，余量 3400。

### 3.2 截断策略（确定性，不用模型）

1. **轮级窗口**：以「她的最后一句」为锚，向前取 20 轮；超过就按 `1/2 头 + 1/2 尾` 保留（头 8 轮定关系基线，尾 12 轮是当前局），中间插 `…省略 N 轮…`。
2. **单轮截断**：她的话 >60 字截到 60；我的话 >80 字截到 80（教练场景不需要长文）。
3. **滚动摘要（规则生成，0 token 成本）**：从记录里抽 4 个事实——当前阶段、最近一次拒绝（原话）、最近一次邀约（原话/无）、她最近 3 条的平均字数 → 压成 2 行 `<pre>` 放在记录前，被窗口丢弃的早期信息只以这 2 行存在。
4. **超限兜底**：组装后 `tokenize` 实测，超预算就按「先砍案例片段 → 再砍失误条目 → 再砍最早 4 轮」顺序削，绝不砍输出预留（砍了会导致三条回复被截成两条半）。

---

## 4. 检索层设计（纯 Swift，零向量库）

现状资产（已核对仓库实际文件）：

- `qg-study/kb/case_index.json` 784KB：`meta{n_docs:29, avgdl:2852.3, k1:1.5, b:0.75, ngram:"cjk-bigram"}`、`docs[29]`（含 `stats` 情境统计）、`df{21694}`、`postings{21694}`，posting 形如 `"我通": [[0,1],[6,1],[9,1],[14,2],[15,1]]`。
- `qg-study/kb/cases_clean.jsonl` 676KB：29 案例、9700 轮，字段 `id/source/shots/n_turns/n_me/n_her/turns[{side,text,kind}]`。
- `qg-study/scripts/retrieve.py`（176 行）：CJK bigram 分词 + BM25(k1=1.5,b=0.75) + `FEATURE_HINTS` 情境加权（拒绝/邀约/冷淡/试探/主动/深夜/暧昧）。
- `rules.json`（20 意图，字段 `code/name/patterns/her_state/wants/strategy/lines/avoid`）、`signal_weights.json`（base 5 + 10 pos + 8 neg + overrides）、`stages.json`（S0–S9 + signals/fallback）、`failure_modes.json`（48 条 `id/name/scene/consequence/fix/source`）。

### 4.1 移植方案（两段式，避免建窗口索引）

```
第一段：文档级 BM25（照搬 retrieve.py 的打分公式）
  tokens = CJK 二元组 + [a-z]{2,} 小写
  idf = log(1 + (N - df + 0.5)/(df + 0.5))
  score += idf * tf*(k1+1)/(tf + k1*(1-b+b*dl/avgdl)) * min(qtf,3)^0.5
  + 情境加权（规则命中 → 给所有案例加分，最多 +0.8）
  → 取 top3

第二段：案例内滑窗定位（新增，解决「她这句话」映射到片段）
  对 top3 每个案例：turns 切成 6 轮窗、步长 3
  窗口分 = 该窗对 query token 的 tf-idf 覆盖 / 窗长惩罚
  取全局 top2 片段（含前后各 1 轮），拼成 ≤200 token 的片段文本
```

第二段只在内存里算 `≤3 × ~700 轮`，纯字符串操作，耗时 <10ms〔估算〕，不需要额外索引文件，也不增加包体。

### 4.2 索引加载与内存

| 项 | 数值 | 依据 |
|---|---|---|
| 索引文件 | 784KB JSON | 实测文件大小 |
| 解析耗时 | 30–80ms（A17 Pro，`JSONDecoder` + 自定义 `postings` 解析） | 〔估算〕 |
| 常驻内存 | 6–9MB（21694 个 token 字符串 + 倒排数组） | 〔估算〕，按 Swift `String`/`[Int32]` 保守估 |
| 优化（可选） | 构建期转成自定义二进制：token 池 + `df` 数组 + CSR 倒排（offsets/ids/tfs），体积降到 ~500KB，加载 <10ms | 〔估算〕 |

加载时机：`App 启动后 async` 加载，不阻塞首屏；内存压力回调时释放并标记「下次检索前重载」。

### 4.3 与模型的分工

检索结果**不直接进模型**，而是先被规则消费：

- top1 案例的 `stats`（她均字数、拒绝数、邀约数、首句来自谁）→ 喂给阶段机与打分器做交叉校验；
- top1 片段的**结构**（她怎么回、我怎么接、走向）→ 作为 2 个 few-shot 之一进提示词；
- 案例 `id` 只展示给人看，**不进提示词**（避免模型编造「案例里说……」）。

---

## 5. 架构方案

### 5.1 模块划分与「用模型 / 用规则」判定

```
Input(粘贴文本/OCR)
  → ① ChatParser          规则  拆轮、判定 side、算间隔、去状态栏噪声
  → ② FeatureExtractor    规则  回复长度/是否提问/emoji/拒绝词/邀约词/深夜/已读不回
  → ③ IntentMatcher       规则  rules.json 20 类 patterns 命中（主/次）
  → ④ Scorer              规则  base 5 + Σ权重 + overrides → band
  → ⑤ StageJudge          规则  stages.json enter_signals/advance_condition，只进半步
  → ⑥ FailureWatch        规则  failure_modes 48 条倒排触发（用户打算做的动作 → 点名 FM-xx）
  → ⑦ CaseRetriever       规则  BM25 + 情境加权 + 滑窗 → top2 片段
  → ⑧ PromptAssembler     规则  §3 预算表 + 截断
  → ⑨ LLMEngine           模型  仅生成「三条回复 + 一句状态解释」
  → ⑩ OutputValidator     规则  JSON schema + 实体白名单校验，不过则重试 1 次 → 降级 lines 台词库
  → ⑪ Presenter           SwiftUI  固定八段式渲染
```

**必须用模型**：⑨（三条回复的语气、进攻性梯度、不复用梗）。
**必须用规则**：③④⑤⑥⑦ —— 这四项是**确定性打分**，模型做只会更差：同一个「嗯」两次跑出两个分，用户没法信任；规则还能做到 0 延迟、0 耗电、可解释（每条信号都能列出来当证据）。
**边界情况**：③ 意图命中为空 → 标「未分类」，此时**才**让模型在生成回复的同时输出 `intent_guess`，但不回写分数。

### 5.2 Xcode 工程目录

```
ChatCoach/
├─ App/
│  ├─ ChatCoachApp.swift
│  └─ AppState.swift                 # @Observable，持有 KB / Engine / 会话
├─ Domain/                           # 纯逻辑，可单测，无 UI 无模型依赖
│  ├─ Models/
│  │  ├─ Turn.swift                  # side/text/kind/gapSeconds
│  │  ├─ Intent.swift                # code/name/patterns/herState/wants/strategy/lines/avoid
│  │  ├─ Stage.swift                 # id/name/enterSignals/advanceCondition/riskSignals
│  │  ├─ FailureMode.swift
│  │  └─ CoachReport.swift           # 输出契约（八段）
│  ├─ Rules/
│  │  ├─ ChatParser.swift
│  │  ├─ FeatureExtractor.swift
│  │  ├─ IntentMatcher.swift
│  │  ├─ Scorer.swift
│  │  ├─ StageJudge.swift
│  │  └─ FailureWatch.swift
│  ├─ Retrieval/
│  │  ├─ Tokenizer.swift             # CJK bigram，与 retrieve.py 同构
│  │  ├─ BM25Index.swift             # postings/df/meta
│  │  ├─ CaseStore.swift             # cases_clean.jsonl 流式读取 + 内存缓存
│  │  └─ CaseRetriever.swift         # 两段式检索
│  └─ Prompting/
│     ├─ TokenBudget.swift           # §3 预算表 + 截断顺序
│     ├─ PromptAssembler.swift
│     └─ OutputValidator.swift       # schema + 实体白名单
├─ Inference/
│  ├─ LLMEngine.swift                # protocol: load/generate(stream)/unload
│  ├─ LlamaCppEngine.swift           # llama.cpp C API 封装（actor）
│  ├─ GenerationConfig.swift         # temp/top_p/top_k/repeat_penalty/n_ctx/kv type
│  └─ ModelManager.swift             # 文件校验、导入、热插拔、降级档切换
├─ Resources/
│  ├─ kb/  rules.json signal_weights.json stages.json failure_modes.json
│  │       case_index.json cases_clean.jsonl
│  └─ models/                        # 空目录，模型不进 bundle（见 §6.2）
├─ UI/
│  ├─ ComposeView.swift              # 粘贴框 + 生成
│  ├─ ReportView.swift               # 八段式
│  ├─ HistoryView.swift
│  └─ SettingsView.swift             # 模型管理 / ctx / KV 量化 / 温度
└─ Tests/
   ├─ BM25GoldenTests.swift          # 对齐 retrieve.py 的 20 条 query 分数
   ├─ ScorerTests.swift
   └─ PromptBudgetTests.swift
```

### 5.3 数据流要点

- 一次生成只加载一次模型：`ModelManager` 保活，`LLMEngine` 用 `actor` 串行化，避免并发解码崩 KV。
- `OutputValidator` 的实体白名单 = 输入聊天的所有名词性片段 ∪ KB 台词库。回复里出现白名单外的专有名词（人名/地名/数字）→ 判为幻觉，重试一次；再失败就用 `rules.json` 对应意图的 `lines` 兜底（保证永远有可用输出）。
- 所有规则模块纯函数、无 I/O → 单测覆盖，Mac 与 iPhone 结果必须逐位一致（这是 §7 基线对比的前提）。

---

## 6. 工程与签名

### 6.1 侧载路线（不上架）

| 路线 | 有效期 | 限制 | 适用 |
|---|---|---|---|
| **免费 Apple ID（Personal Team）** | **7 天** | **10 App ID / 3 台设备 / 每台最多 3 个 App**，到期需重装〔官方 developer.apple.com 账号说明原文〕 | 想零成本先验证 |
| **付费 Apple Developer Program（$99/年）** | 1 年 | 可加 `increased-memory-limit` 等 entitlement；100 台设备；可用 Xcode Cloud 自动重签 | **推荐**，自用最省事 |
| **AltStore Classic / SideStore** | 仍受 7 天证书约束 | 需一台常开的 Mac/PC 跑 AltServer（SideStore 可纯端上刷新），自动续签 | 免费路线的最佳体验 |
| **TrollStore** | 永久（免签名） | **仅 14.0b2–16.6.1、16.7 RC、17.0**；官方 README 明写「17.0.1+ 永不支持」 | **不适用于 iOS 26** |
| 越狱 + 自签 | — | iOS 26 无公开越狱 | 不适用 |

结论：**iOS 26 的 iPhone 15 Pro → 付费账号直接 `xcodebuild` 装到本机**，一年一续；不想花钱就 AltStore + 手机日历加 7 天提醒。

### 6.2 模型文件（2.5GB）怎么落地

三条路，按推荐排序：

1. **导入式（推荐）**：App 内「导入模型」→ `UIDocumentPickerViewController`/`fileImporter` 选 `.gguf`（从 Mac 用 AirDrop「文件」或 iCloud Drive 放进去）→ 复制到 `Application Support/Models/`，`setResourceValues(isExcludedFromBackup: true)`，落 SHA256 白名单校验。
   - 好处：App 包体 <10MB，重装不重传（AltStore 重签保容器）。
   - 必须做 `isExcludedFromBackup`，否则 iCloud 会尝试上传 2.5GB。
2. **局域网首下**：App 内起一次性 HTTP 请求到 Mac 的 `python -m http.server`，支持 Range 续传 + 进度条。适合懒人。
3. **打进 bundle**：不推荐 — IPA 2.5GB，每次 7 天重签都要重传，且免费账号安装极慢。

模型目录支持多档并存（`qwen3-4b-q4.gguf` / `qwen3-1.7b-q4.gguf`），设置页可切换，切换即 `unload + load`。

### 6.3 体积与内存红线（jetsam）

- 单 App 可用内存由系统 jetsam 按机型定，**没有公开的官方数字**；工程上用 `os_proc_available_memory()` 实测当前可用量再决定加载哪档模型〔官方 API〕。
- 加 `com.apple.developer.kernel.increased-memory-limit`（iOS 15+，官方 entitlement），可让「核心功能」突破默认上限；官方同时要求：**必须在拿不到额外内存时也能正确工作**，并提示高内存会影响系统性能〔官方原文〕。MLX 的官方示例 `LLMEval` 就是靠它跑 8B 模型〔官方 README〕。
- 规划红线（估算，需在真机用 Instruments 校准）：
  | 机型 RAM | 默认上限量级 | 加 entitlement 后 | 本 App 峰值预算 |
  |---|---|---|---|
  | 8GB | ~3.5GB | ~5GB | **≤3.2GB**（4B Q4 + KV q8 + 余量） |
  | 6GB | ~2.7GB | ~3.5GB | ≤2.2GB（1.7B Q4） |
  | 4GB | ~1.8GB | ~2.2GB | 不加载模型 |
- 硬性工程纪律：
  1. 启动先 `os_proc_available_memory()`，低于「模型体积 × 1.35」就自动降到下一档；
  2. 后台（`didEnterBackground`）立即 `unload`，回前台重载（重载 2.5GB mmap ≈ 0.3–1s〔估算〕，可接受）；
  3. 监听 `ProcessInfo.thermalState`，`.serious` 起降档，`.critical` 停生成只给规则输出；
  4. 不用 `Data(contentsOf:)` 读模型（会翻倍内存），只用 mmap 路径（llama.cpp 默认 mmap）。

---

## 7. 最小验证路径

### 7.1 Mac 基线（先做，1 天）

1. Mac 上 `llama.cpp` + **同一个** `Qwen3-4B-Instruct-2507-Q4_K_M.gguf`，`-c 4096 --cache-type-k q8_0 --cache-type-v q8_0 -t 6`。
2. 用同一份 prompt 模板 + 同一份 `kb/`，把 `retrieve.py` 的检索结果灌进 prompt（先用脚本把 20 条样本的 prompt 全部落盘成 `prompts/*.txt`，保证 Mac 与手机**字节一致**）。
3. 20 条真实输入（覆盖：冷淡、邀约、拒绝、试探、深夜、暧昧 6 类，每类 3–4 条），温度固定 `0.6 / top_p 0.9 / seed 42`。
4. 记录 5 个指标：
   - 状态准确（人工 1–5）
   - 意图命中（与规则判定比对，规则为准）
   - 分数偏差（|模型建议分 − 规则分|）
   - 回复可用性（人工 1–5，三条分别评）
   - 耗时：prefill / decode / 总时长（llama.cpp 自带 `llama_perf`）

### 7.2 上手机（1–2 天）

同一 20 条、同一 prompt 文件、`temp=0`：

| 对比项 | 方法 | 通过标准 |
|---|---|---|
| 质量一致性 | 手机输出 vs Mac 输出人工 1–5 双盲，算平均差 | 差值 ≤ 0.3 分 |
| 结构合规 | 三条回复齐全 / JSON 合法 / 无幻觉实体 | 20/20 通过 |
| 速度 | 首 token P95、decode tok/s | 首 token P95 ≤ 8s（4K ctx，~1000 token 前缀）；decode ≥ 8 tok/s |
| 内存 | Instruments + `os_proc_available_memory` | 峰值 ≤ 3.2GB（8GB 机型），全程无 jetsam |
| 热 | 连续 10 次生成后 `thermalState` | 不进入 `.critical`；进入 `.serious` 时降档生效 |

**实现顺序（PoC ≤200 行，直接可跑）**：见 §10（已写盘为 `qg-study/design/poc/poc.swift`，188 行；检索部分已在真实 kb 上跑通并给出实测数字）。

---

## 8. 风险与降级

| 风险 | 具体表现 | 应对（工程动作） |
|---|---|---|
| **幻觉：编造她说过的话** | 模型在「状态」里写「她说她其实很在乎你」，记录里没有 | ① **结构上消除**：模型不写「她的状态」，只写三条回复 + 一句 `why`；八段里的状态/意图/分数/阶段全部规则产出。② `OutputValidator` 实体白名单：回复与 `why` 中出现的专有名词必须来自输入或 KB，否则重试 1 次 → 用 `lines` 兜底。③ 系统提示硬约束一句：`只依据<her>标签内的原话，禁止补充她没说过的事实`。④ **索引期剔除课件行**——实测案例库 turns 里混有课程台本（「速约五术【撒网术】」等），会把「她没说过的话」当上下文喂进去，必须按 `kind` 白名单过滤，见 §10.3。 |
| **中文俚语/网络用语弱** | 「笑死」「6」「蚌埠住了」「你在叠甲吗」被判成中性或误解 | ① KB 侧扩 `FEATURE_HINTS` + 建 `slang.json`（每词 → pos/neg/中性 + 权重），**在规则层消化**，不指望 4B 模型。② few-shot 用真实案例原句（29 案例里的口语），不用课程书面台词。③ 意图命中为空时输出「未分类」而不是硬猜。 |
| **长聊天记录超上下文** | 9700 轮里挑一段 80 轮的对话 | ① §3.2 轮级窗口 + 2 行规则摘要。② 硬超限就分段：先对最早 40 轮做**规则摘要**（只抽事实：拒绝次数/邀约/她最长的一句），不带入模型。③ 设置里给「长对话模式」8192 ctx（仅 8GB）。 |
| **发热降频** | 连续用 10 分钟后 tok/s 掉 40%+，机身烫 | ① 单次生成上限 `max_tokens=380`（三条回复够用），不生成解释长文。② `thermalState == .serious` → 切 1.7B；`.critical` → 只出规则结果并提示「手机太热，先给结论」。③ 生成结束立即 `unload`（自用场景可接受，省电省热）。④ 关闭后台 App 刷新，避免后台被唤醒跑推理。 |
| **签名过期 App 打不开** | 7 天后图标点了没反应 | 付费账号（1 年）；或 AltStore 自动续签 + 日历提醒；模型放 Application Support 不受重签影响。 |
| **首 token 太慢** | 用户粘贴后等 10s+ | ① 前缀裁剪到 ≤1000 token。② `prewarm`：进入编辑页就 `llama_init_from_model` + 预填系统提示（KV 复用）。③ 流式输出 + 骨架屏，先出「她的状态/分数」（规则即时），回复后到。 |

---

## 9. 参考来源

- Apple TN3193《Managing the on-device foundation model's context window》— 4096 token/session、中文 1 字≈1 token、超限错误处理：https://developer.apple.com/documentation/technotes/tn3193-managing-the-on-device-foundation-model-s-context-window
- Apple Foundation Models 框架总览（iOS 26+，需 Apple Intelligence 设备）：https://developer.apple.com/documentation/foundationmodels
- Apple《Running a Core AI model in a Foundation Models session》— **需 macOS 27 / iOS 27 / Xcode 27**：https://developer.apple.com/documentation/foundationmodels/running-a-core-ai-model-in-a-foundation-models-session
- Apple Entitlement `com.apple.developer.kernel.increased-memory-limit`（iOS 15+，`os_proc_available_memory`）：https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.kernel.increased-memory-limit
- Apple 开发者账号说明（Personal Team：10 App ID / 3 设备 / 每设备 3 App / 7 天过期）：https://developer.apple.com/help/account/basics/about-your-developer-account
- TrollStore README（支持 14.0b2–16.6.1、16.7 RC、17.0；17.0.1+ 永不支持）：https://github.com/opa334/TrollStore
- llama.cpp（GGUF/Metal/mmap）：https://github.com/ggml-org/llama.cpp
- swift-llama-cpp（SwiftPM + XCFramework，pins b11960）：https://github.com/pgorzelany/swift-llama-cpp
- MLX Swift Examples / LLMEval（iOS 示例、increased-memory-limit、debugger 外跑更快）：https://github.com/ml-explore/mlx-swift-examples
- MLX Swift LM（可复用 LLM 库）：https://github.com/ml-explore/mlx-swift-lm
- Qwen3 官方 README（Apache-2.0、Instruct-2507 纯非思考）：https://github.com/QwenLM/Qwen3
- 体积数据（官方 registry）：https://ollama.com/library/qwen3/tags ；https://ollama.com/library/qwen2.5:3b ；https://ollama.com/library/gemma3n/tags
- iPhone 端 tok/s 社区表（单来源，可信度中低）：https://github.com/Life-Ambassadors-International/GAIA-iOS-Autonomous-AI

---

## 10. PoC（188 行，已写盘，检索部分已在真实 kb 上跑通）

### 10.1 落点与运行

| 文件 | 行数 | 作用 |
|---|---|---|
| `qg-study/design/poc/poc.swift` | **188** | 分词 → BM25 → 情境加权 → 案例内滑窗 → §3 预算组装 → 落盘 20 份 prompt |
| `qg-study/design/poc/poc_check.py` | 159 | 同算法的 Python 镜像。**目的是在没有 Swift 工具链的机器（本机是 Windows）上验证算法与真实 kb 的检索结果**，让 Swift 版上 Mac 首跑时预期值已知 |
| `qg-study/design/poc-out/prompts/*.txt` | 20 份 | 已生成的完整 prompt，可直接灌给 Mac 上的 llama.cpp 做 §7.1 基线 |

```bash
# Mac 上首跑（无第三方依赖，纯 Foundation）
cd qg-study/design/poc
swiftc -O poc.swift -o poc
./poc ../../kb ../../design/poc-out
```

### 10.2 实测结果（真实 kb：`case_index.json` 800KB / 29 案例 / 9704 词项）

```
索引: n_docs=29 avgdl=2852.3 k1=1.5 b=0.75 df=21694 案例=29
20 条样本检索：top1 vs top2 分数差中位 = 4.51        ← 区分度够，不会出现「谁都差不多」
案例片段（top2 拼接）字符数中位 = 125
prompt 字符数（≈token，CJK 1 字≈1 token）
  · 会话起始剖面（记录短）   381 – 686，中位 ~530
  · 完整 16 轮记录剖面       490 – 879，中位 618
```

**关键结论：prompt 实际只用到 Profile A 预算（2935）的 21%。** 瓶颈不在「装不下」，而在绝对耗时——见 §10.4。这也说明 §3.1 的余量不是浪费，是给长记录留的真实空间。

### 10.3 跑 PoC 时发现的真问题（落地前必须修）

案例库的 `turns` 里**混进了课程台本文本**，被当成 `her` 轮参与了 BM25 与滑窗。实测样本里就出现了这类 query：

```
"速约五术【撒网术】"   "陌陌攻略《魅男原"   "心疼指数（对方的反馈"   "女性双向分类系统"
```

后果：检索会把这些**课件行**当成「她说的话」推给模型 → 模型据此编造她说过的话（正好命中 §8 的头号风险）。

修法（索引期一次搞定，运行期零成本）：

1. 建索引与建窗口时，`turns` 只接受 `kind` 属于「真实聊天」白名单的条目（`kind` 字段已存在），台本/课件行只进 `lines` 台词库、不进倒排与滑窗；
2. 兜底门槛：单轮文本里出现 `【】`、`《`、`（`未闭合、或长度 >120 且含「术/攻略/指数/系统」等词，判为课件行剔除；
3. 修完后 `df` 会下降、`avgdl` 会变，需重建 `case_index.json`——重建脚本直接复用 `retrieve.py` 的索引构建逻辑即可。

### 10.4 时间预算更正：decode 才是主约束，不是 prefill

按 §2.2 的 70–120 tok/s prefill、10–14 tok/s decode：

| 场景 | 计算 | 结果 |
|---|---|---|
| 首 token（含 700 token 前缀，无缓存） | 700 / 80 | **≈ 6–10 s** ← 用户感知最差 |
| 生成三条回复 + why（约 200 token） | 200 / 12 | **≈ 14–20 s** |
| 生成 380 token（旧上限） | 380 / 12 | ≈ 30 s ← 不可接受 |

三条工程动作（按收益排序）：

1. **输出硬上限 200 token**：三条各 ≤40 字 + `why` ≤30 字。这一条把生成时间从 30s 砍到 16s，且回复质量几乎不变（教练回复本来就不该长）。
2. **KV 前缀复用（最关键）**：`系统提示 + kb 摘要 + 案例片段` 在同一会话里是稳定的，只有新增轮在变。用 llama.cpp 的 prompt cache（保存/恢复 seq state）后，TTFT 从 6–10s 降到 **1–3s**〔估算〕。UI 上体现为「粘贴即出结果」。
3. **两段式渲染**：规则部分（状态/意图/分数/阶段/失误）**<50ms 立即出**，模型的三条回复流式补进来。用户永远不用等一个空白屏。

### 10.5 188 行怎么分的

| 段 | 行数 | 内容 |
|---|---|---|
| 1 分词 | ~20 | 连续汉字二元组、拉丁词 ≥2 字母小写（与 `retrieve.py` 同构） |
| 2 索引 | ~35 | 直接吃 `case_index.json`；`docs` 无 `dl` 时用倒排表反推，避免格式耦合 |
| 3 BM25 | ~18 | idf / denom / `min(qf,3)^0.5` 逐项对齐 `retrieve.py` |
| 4 情境加权 | ~12 | 拒绝/邀约/她均字数三类（`FEATURE_HINTS` 的同义实现） |
| 5 案例库 | ~15 | 流式读 `cases_clean.jsonl` |
| 6 滑窗定位 | ~20 | 6 轮窗 / 步长 3 / idf 覆盖 ÷ 窗长惩罚 |
| 7 预算组装 | ~15 | §3.1 Profile A 的字符裁剪 |
| 8 主流程 | ~50 | 抽 20 条样本 → 检索 → 组装 → 落盘 + 打印指标 |

### 10.6 接模型（PoC 的最后一步，12 行）

```swift
// 接在 poc.swift 末尾：把组装好的 prompt 交给 llama.cpp
var mparams = llama_model_default_params()          // 默认 mmap，勿关
mparams.use_mmap = true
let model = llama_model_load_from_file(path, mparams)!
let ctx = llama_init_from_model(model, llama_context_default_params())!
var tpl = llama_model_chat_template(model, nil) ?? ""
let prompt = String(cString: llama_chat_apply_template(tpl, &msgs, msgs.count, true, &buf, buf.count))
// 关键三参数：ctx 4096 / KV q8_0 / 输出上限 200
// llama_context_params: n_ctx = 4096, type_k = GGML_TYPE_Q8_0, type_v = GGML_TYPE_Q8_0
// llama_sampler_chain: temp 0.6 → top_p 0.9 → top_k 40 → penalties(repeat 1.1)
```

生成完 `llama_free_model` + `llama_free` 释放（§6.3 纪律 2），或者保留 context 以便 §10.4 的 KV 复用。

### 10.7 首跑验收（Mac，1 小时）

1. `swiftc -O` 零警告编过，`./poc` 打印 20 行结果，`prompts/01..20.txt` 落盘；
2. 用 `prompts/01.txt` 手喂 llama.cpp，确认模型输出的 JSON 能被 `OutputValidator` 的 schema 吃下（三条齐全、无双引号未转义）；
3. 检查 20 份 prompt 里有没有出现「她没说过的话」被当成上下文（这是 §10.3 那个 bug 的回归测试）；
4. 固化这 20 份 prompt 作为 §7.1 的基线样本，之后任何 prompt 改动都重跑对比。
