# SOP：iPhone 16 Pro（iOS 27）侧载「聊天教练」

> 对象：`QGChatCoach-unsigned.ipa`（未签名，需要在你自己的机器上重签一次才能装）
> 更新时间：2026-12-13 · 适用：iOS 17.0 以上全部版本（含 27）

---

## 0. 先看你手上是什么（别装错包）

| 项 | 值 |
|---|---|
| 文件 | `qg-study/local/build/QGChatCoach-unsigned.ipa` |
| **以哪份为准** | `ipa` 分支的 `commit-meta.txt`（每次构建会覆盖，sha 会变）；下表是写这份 SOP 时的版本 |
| 大小 / 指纹 | 4,189,394 字节 · sha256 `ac19b40d00e89d4c97e397372b8505cf5b952fa3449f0bc09ffc635276d101e8`（run 49074935621 / sha ccef788） |
| Bundle ID | `com.qgstudy.coach` |
| 显示名 | 聊天教练 |
| 最低系统 | iOS 17.0（你的 27 没问题） |
| 架构 | arm64 单一架构（16 Pro 原生） |
| 里面有什么 | 主程序 1.7MB + `Frameworks/llama.framework/llama` 12.7MB + `kb/` 八份知识库 |
| 模型 | **不在包里**，装完 App 自己导入 1.96GB 的 `qwen2.5-3b-instruct-q4_k_m.gguf` |

**这个包是「未签名」的**：没有开发者证书、没有描述文件。所以任何工具装它，第一步都是「用自己的 Apple ID 重签一遍」——不是缺陷，是设计。

---

## 1. 三条路，选一条

| 路线 | 需要什么 | 有效期 | 适合你吗 |
|---|---|---|---|
| **A. Windows + Sideloadly** | Windows 电脑 + 数据线 + Apple ID（免费即可） | **7 天**，到期重签一次（数据不丢） | ✅ **首选**，10 分钟搞定，不入坑 |
| B. AltStore | 同上，但电脑要常开同一 WiFi | 7 天，**自动续** | 电脑不常开就别选 |
| C. 轻松签 / Esign | 一张 p12 证书 + 描述文件（个人 ¥688/年 或企业证书） | 1 年 / 随时被吊销 | 已有证书才用；没有就别买 |

下面按 A 走，B、C 只写差异。

---

## 2. 路线 A：Sideloadly（Windows 11）★ 装完就不用看本节，直接用 §4.6

### 2.1 准备（只做一次）

1. **装 USB 驱动**：微软商店搜 **Apple Devices**（Apple 官方出的那个），装完打开一次。
   - 别用「Microsoft Store 版 iTunes」，Sideloadly 认 Apple Devices 的驱动。
2. **手机开信任**：数据线插上 → 手机弹「要信任此电脑吗」→ **信任** → 输锁屏密码。
3. **装 Sideloadly**：`https://sideloadly.io` 下 Windows 版，一路下一步。
4. **备一个 Apple ID**：主号能用，但**建议小号**（免费账号每周有调用次数限制，风控认设备不认人）。
5. **准备密码**：Sideloadly **要你的 Apple ID 账号密码本身**，不是 App 专用密码
   （0.80 的弹窗原话：`App-specific passwords are not supported.`）。
   输完会弹 2FA，输手机上收到的六位数字；这台设备信任后，之后重签通常不用再输。
   介意主号就别用主号 —— 免费账号的限制是「每台设备每周 10 个 App ID」，与账号大小无关。

### 2.2 签名安装（每次换版本都做）

1. Sideloadly 顶部 **IPA** 栏拖入：`local/build/QGChatCoach-unsigned.ipa`
2. **Apple account** 填 Apple ID（你的截图里是 `+8618356407375`，9 个 App ID 余量）；
   密码框填**账号密码本身**，点 OK 后会弹 2FA，输手机上收到的六位码
3. **iDevice** 选你的 iPhone（列表里能看到 `iPhone 16 Pro`）
4. 点 **Advanced Options** 只看一项：`Bundle ID` 保持 `com.qgstudy.coach` 不要动
   （只有报「已存在」时才改成 `com.qgstudy.coach2`，改了就相当于另一个 App，旧数据不共享）
5. 点 **Start** → 会依次做：登录开发者服务 → 注册设备 UDID → 申请描述文件 → 深度签名 → 安装
6. 进度到 `Done` 后，手机桌面就有「聊天教练」

> 第一次会慢（要注册 App ID + 设备），大约 1–3 分钟；之后重签 30 秒。

### 2.3 手机端还要两步（不做会闪退）

1. **信任开发者证书**
   `设置` → `通用` → `VPN与设备管理` → 开发者 App 下看到
   `Apple Development: <你的邮箱>` → 点进去 → **信任**
2. **打开开发者模式**（iOS 16 起强制，27 一样）
   `设置` → `隐私与安全性` → 滑到底 → **开发者模式** → 打开 → **重启** → 重启后弹窗再点「打开」

   ⚠️ 这一项**有时要等应用装完才出现**。找不到就先做第 1 步、重启一次再看。

### 2.4 首次启动

1. 点「聊天教练」→ 允许必要权限（本地网络不需要）
2. 进 **设置 → 导入模型** → 选 `qwen2.5-3b-instruct-q4_k_m.gguf`（1.96GB）
   - 文件怎么放进手机：`文件` App 里放到「我的 iPhone」任意目录（AirDrop / 微信传文件 / 爱思助手都行）
   - 导入后 App 会把它复制到自己的目录，**原文件可以删**
3. 内存门槛：iPhone 16 Pro 8GB，App 要求「模型 2GB × 1.35 = 2.7GB 可用」→ 通过
4. 等进度条走完 → 回主界面

---

## 3. 路线 B：AltStore（要自动续签才选）

1. Windows 装 **AltServer**（altstore.io）+ 商店版 **iCloud** + **Apple Devices**
2. 托盘 AltServer 图标 → `Install AltStore` → 选设备 → 输 Apple ID
3. 手机装好后：**AltStore → My Apps → 左上 +** → 选 ipa → 输 Apple ID
4. 续签条件：手机和电脑**同一 WiFi**、AltServer 常驻托盘、AltStore 开了「后台 App 刷新」
5. 差异：Sideloadly 手动 7 天一次；AltStore 自动，但电脑必须在线

---

## 4. 路线 C：轻松签 / Esign（有证书才用）

1. 导入 p12 证书 + mobileprovision 描述文件（描述文件里必须包含这台设备的 UDID）
2. 导入 ipa → **必须开「深度签名」**（不然 `llama.framework` 没签，一进推理就闪退）
3. 安装 → `设置 → 通用 → VPN与设备管理` 信任描述文件
4. 风险：企业证书随时被吊销（表现为「无法验证 App」），个人证书 1 年

---

## 4.5 不想用电脑？两条「手机端」方案

**先说清楚一件事**：装完这个 App 之后，**手机上不需要任何别的软件**。Sideloadly 走 USB 把 App 推进去，
签名是电脑那边做的，手机只负责「信任 + 开发者模式」。下面两条是为了「不想每次插电脑续签」才需要。

| 路线 | 手机上装什么 | 首次要不要电脑 | 续签在哪做 | 前提 |
|---|---|---|---|---|
| **D. SideStore** | SideStore | **要，一次**（生成配对文件 + 把 SideStore 推进去） | **手机上**（自带 WireGuard 回环自签） | SideStore 当前版本要支持你这台设备/系统；不支持就退回路线 A |
| **E. 轻松签 / SignTools** | 轻松签（或 SignTools） | 不要 | 手机上 | **必须有一张证书**（p12 + 描述文件）；免费 Apple ID 在手机上也要证书，所以这条路要么买个人证书，要么继续用 A |

路线 D 的最小步骤（一次性）：

1. 电脑上生成配对文件（SideStore 官方文档给的 `jitterbugpair`，产物是 `*.mobiledevicepairing`）
2. 用 Sideloadly 把 **SideStore 的 ipa** 推进手机（就是你现在这个窗口，换 ipa 而已）
3. 手机上：SideStore 里导入配对文件 → 打开它的 LocalDevVPN → 在 SideStore 里装 `QGChatCoach-unsigned.ipa`
4. 之后每 7 天在手机上点一次 Refresh（同一个 App 数据不丢）

路线 E 的最小步骤：

1. 手机浏览器装轻松签 → 导入证书与描述文件（描述文件要含本机 UDID）
2. 导入 `QGChatCoach-unsigned.ipa` → **开「深度签名」**（否则 `llama.framework` 未签，一进推理就闪退）
3. 安装 → 信任描述文件

---

## 4.6 装好之后怎么用（真实界面文案，照着点）

**§2.2 / §2.3 是电脑端签名步骤，装完就不用再看了。** 下面这三屏才是你每天用的。

### 第一步：把模型放进来（1.96 GiB）—— 三条路，选一条

| 路子 | 怎么做 | 适合 |
|---|---|---|
| **A. iCloud（推荐）** | 电脑装 `iCloud for Windows` → 把 `C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\local\models\qwen2.5-3b-instruct-q4_k_m.gguf` 复制到 `iCloud Drive` → 手机「文件」App → iCloud 云盘 → 等它下载完 | 有 WiFi、想稳 |
| **B. 手机直接下** | 手机 Safari 打开 `https://modelscope.cn/models/Qwen/Qwen2.5-3B-Instruct-GGUF` → 下 `qwen2.5-3b-instruct-q4_k_m.gguf` → 存到「文件」→「下载」 | 不想折腾电脑 |
| **C. 爱思助手** | 3uTools → 文件管理 → 把 gguf 推进 App 的沙盒目录 | 已经装了 3uTools |

> 微信/QQ 传不了：文件 1.96 GiB，超过它们的单文件上限。

### 第二步：在 App 里导入并加载

1. 打开「聊天教练」→ 底部 **设置**（第三个 tab）
2. `本地模型` 这一组 → 点 **「导入 .gguf」**（带下载图标那一行）→ 选刚放进去的文件
3. 列表出现 `qwen2.5-3b-instruct-q4_k_m.gguf` 和 `1.96 GB` → 点右边 **「加载」**
4. 同屏 `运行时` 组里看 **状态** 变成就绪、**可用内存** 大于 2.7 GB（16 Pro 是 8GB，能过）
5. 想省内存就把 `长上下文模式` 关掉（8GB 机型建议关）

### 第三步：出报告

1. 底部 **教练**（第一个 tab，标题「聊天教练」）
2. 大输入框里贴对话，两种都行：
   - 整段：`我：在干嘛` 换行 `她：刚下班，累死了`（多轮就继续按这个格式写）
   - 只贴她那一句：`她：刚下班，累死了`
3. 点 **「出报告」**（想先看分数就点旁边的 **「只看打分」**）
4. 首次生成要 12–20 秒（模型刚加载完第一次更慢），出：阶段/分数 → 三条回复（稳 / 进 / 退）→ 别做什么
5. 挑一条复制发出去

### 出问题看哪里

- `教练` 页顶部红条「知识库资源缺失」→ kb 没打进包，找我
- `设置` 页 `状态` 一直不是就绪 → 模型没加载成功，点「卸载模型释放内存」再点「加载」
- 生成报内存不足 → 关长上下文模式、关掉后台其它 App
- 生成很慢（>40 秒）→ 插电、关低电量模式、等手机降温

---

## 5. 免费 Apple ID 的硬限制（记住这几条就不会慌）

| 限制 | 数值 | 撞上了怎么办 |
|---|---|---|
| 签名有效期 | **7 天** | 到期 App 打不开 → 用同一 Apple ID 覆盖重签，**App 内数据（含已导入模型）保留** |
| 同时安装 | 3 个（同一个 Apple ID 签的） | 删掉不用的 |
| 每周可注册 App ID | 10 个 | 下周自动恢复；别反复改 Bundle ID |
| 功能限制 | 无推送、无 iCloud、无后台长驻 | 本项目都不需要 |

想免掉 7 天：Apple Developer Program（¥688/年）→ 用同一个 Apple ID 重签，有效期 1 年、无 3 个限制。

---

## 6. 装完立刻验收（这一步才是重点）

1. 拿一句**真实**的她的话贴进去（别用例句）
2. 记两个数：**出结果多少秒**、**三条能不能直接发**
3. 期望：12–20 秒出三条（稳 / 进 / 退），格式是
   `{"steady":"…","push":"…","pull_back":"…"}`
4. **失败也要有信息**：把屏幕上/日志里的原始输出整段留给我 —— 能直接对到 grammar 和提示词，不用猜

判定标准就一句：**三条里有一条能直接发出去**。

---

## 7. 排障表

| 症状 | 原因 | 动作 |
|---|---|---|
| `network error reaching Apple's login server … (os error 10054)` / `-80045` | 登录 Apple 账号这一步被掐断：① Sideloadly 用的第三方 anisette 服务连不上 ② 本机网络/防火墙 reset ③ 「On-Device Anisette」开着但本机没有可用组件 | 见下方 §7.1，按 ①→④ 顺序试 |
| `Unable to install` / `profile` 报错 | 免费账号本周 App ID 额度用完，或描述文件没含设备 | 等下周 / 换 Apple ID / 先删旧 App ID 对应的 App |
| 装完点图标闪退 | ① 开发者模式没开 ② 框架没深度签名 | 先查开发者模式；再用 Sideloadly 重签（它默认深度签） |
| 提示「未受信任的开发者」 | 证书没信任 | `设置 → 通用 → VPN与设备管理 → 信任` |
| 7 天后打不开 | 签名过期 | 覆盖重签，别先卸载 |
| 点了「导入模型」选不到文件 | 文件不在「我的 iPhone」本地目录（在 iCloud 云盘里） | 先「下载」到本地，或换个目录 |
| 导入后卡在加载/被杀 | 模型没拷完整 / 可用内存不够 | 删了重导；关掉其他 App 再开 |
| 生成很慢（>40 秒） | 后台在索引或手机过热 | 插电、关闭低电量模式、等设备降温 |

---

## 7.1 `os error 10054` / `-80045` 专项（登录 Apple 账号这步被掐断）

顺序照做，做完一道就重试一次（不必全做完）：

1. **换成远程 Anisette**：Sideloadly → `Advanced Options` → 勾 **Remote Anisette** → Start。
   新版默认是远程，但如果之前勾过「On-Device Anisette」就要去 `Settings → User Customizations` 把它**关掉**再看。
2. **换网络**：把电脑网络换成**手机热点**（USB 或 WiFi 都行）再 Start。
   这条是社区里最常见的解法——10054 基本都是本机网络/运营商/防火墙把连接 reset 了。
3. **系统级代理**：Sideloadly **自身不支持代理/VPN 设置**，只能靠系统 TUN（Clash/V2rayN 的 TUN 模式、或全局 VPN）接管流量，然后重试。
4. **放行防火墙 + 校正时间**：Windows 防火墙允许 `Sideloadly.exe` 出站；管理员命令行 `w32tm /resync` 校时（时间错会让 TLS 直接失败）。
5. **仍失败就换工具**（同一台电脑、同一个 Apple ID）：
   - 爱思助手（3uTools）→「IPA 签名」：国内网络路线，不吃第三方 anisette；
   - AltServer / SideStore：社区维护更勤，anisette 端点可选；
   - 买个人开发者证书（¥688/年）+ 轻松签：完全不碰 Apple 登录服务，1 年有效。

> 背景（2026-10 起的变化）：Apple 收紧 GrandSlam 登录，公开 anisette 服务的客户端身份对不上就会被拒，
> 表现为 `-80045` / `-22411` / 10054。所以「换 anisette 端点」和「换网络」这两条比换工具更有效。

---

## 7.2 装好了但打不开 / 点开闪退

**2026-12-13 真机结论（已修，v0.1.1 起）**：不是内存，也不是签名。崩溃报告（`notes/evidence/crash-2026-12-13-1445*.ips`）指向
`qg.llama.engine → llama_sampler_chain_accept → llama_grammar_accept_token → C++ throw → abort()`。
两处真因：① 新版 llama.cpp 的 `llama_sampler_sample()` 内部已经 accept，代码又手动 accept 一次，语法栈被走两步提前掏空；
② 语法匹配完 root（`}`）之后只允许 EOG，而 Qwen 的收尾是 `<|im_end|>`，继续采样就是在赌。
修法：去掉手动 accept、自己数括号闭合即停、遇到 `<|im_end|>` 就断。同类问题再出现，先看 `qg.log` 里「llama 生成 … tok/s」有没有打出来。

按这个顺序查（通用）：

1. **开发者模式到底开了没**
   `设置` → `隐私与安全性` → 滑到底 → `开发者模式`：开关必须是**打开**状态，而且**改完必须重启过**。
2. **证书信任了没**
   `设置` → `通用` → `VPN与设备管理` → 看有没有 `Apple Development: <你的邮箱>` → 点进去 → `信任`。
3. **闪一下白底就退 = 签名不完整**（最常见是 `llama.framework` 没被签）
   处理：**不要卸载**，直接用同一个 ipa 覆盖重签一次（§2.2 全流程），`Advanced Options` 里不要勾任何「移除 / 跳过」类选项。
4. **取崩溃日志与运行日志**（别猜）
   崩溃：`设置` → `隐私与安全性` → `分析与改进` → `分析数据` → 找 `QGChatCoach-2026-…ips`。
   运行：`文件` App → 我的 iPhone → 聊天教练 → **`qg.log`**（v0.1.1 起，记录模型加载、tokens/s、错误）。

> 判读口诀：`code signature invalid` → 重签；`Library not loaded … llama.framework` → 框架没进包/没签；
> `llama_grammar_accept_token` + `abort` → 采样/语法链用错（见上）；`Killed: 9` + JetsamEvent → 内存。

---

## 8. 续签节奏（贴在日历里）

- 装好当天记一笔：**7 天后重签**
- 重签 = 重复 §2.2 一遍（ipa 不用换，除非我给了新版本）
- 换新版本 ipa 时：直接拖新的覆盖签名，**不要先卸载**（卸载会删掉模型，得重导 1.96GB）

---

## 9. 已修：Info.plist 键丢失（这一版 ipa 已修好）

旧版 ipa 的 `Info.plist` 里丢了 `UIFileSharingEnabled`（`project.yml` 的 `info.properties` 只写了显示名，CI 上 xcodegen 重新生成时覆盖掉手工键）。
**2026-12-13 起已修**：键搬到 `project.yml` 的 `info.properties`，新 ipa（run 49074935621）实测六个键齐全。
所以现在两条导入路径都通：`文件` App 里能看到「聊天教练」文件夹直接拖 gguf，或用 **App 内 → 设置 → 导入模型**。
