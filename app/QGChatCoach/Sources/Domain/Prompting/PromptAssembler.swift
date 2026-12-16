import Foundation

/// 提示词组装 —— 与 scripts/render_prompt.py 的 `render()` 逐段对齐。
///
/// v10 的提示词不再只是「六问 + 记录」，而是九段：
///   SYSTEM → <her> → <anchor> → <tone_ref> → <method> → <watch> → <rules> → <record> → <out>
/// 其中 `<anchor>` 是 82% 贴率的关键：只给她原话里的实词，不给句子，模型就没法滑回通用话术。
/// `<out>` 永远是最后一段，也是唯一不许被预算削掉的一段 —— 少了它模型会连着解释一起写。
///
/// 铁律：永不削输出预留。三条回复被截成两条半，比少给一个案例片段糟得多。
enum PromptAssembler {
    struct Budget {
        /// SYSTEM + RULES 两段固定文本（v10 全文约 1.3k 字，留足余量）
        var system = 2400
        var method = 620
        var cases = 200
        var failures = 140
        var record = 900
        var fewShot = 0
        var output = 700
        var overhead = 90

        static let profileA = Budget()
        /// 长对话模式（8GB 机型手动开）：方法层与记录一起放大，案例仍压着
        static let profileB = Budget(method: 700, cases: 300, record: 2600, output: 900)
    }

    /// token ≈ 汉字数，够用；真按 BPE 数会引入第三方依赖，收益不值得。
    static func approxTokens(_ s: String) -> Int { s.count }

    static func build(report: CoachReport?, record: [String], snippets: [Snippet],
                      budget: Budget = .profileA, fewShot: [(String, String)] = [],
                      her: String? = nil, anchors: [String] = [],
                      rules: String = PromptText.rules) -> String {
        let herText = her ?? report?.lastHer ?? lastHerLine(record)

        // SYSTEM 与 RULES 是固定文本，共享 system 预算；只有 rules 允许被截
        let sys = PromptText.system
        let rulesText = clip(rules, max(200, budget.system - sys.count))

        let method = clip(report.map(methodBlock) ?? "（无规则分析，直接按她这句的内容回）",
                          budget.method)

        // 案例只剩语气校准：一条，且明说不是模板
        var caseBlock = snippets.prefix(1).map(\.text).joined(separator: "\n")
        caseBlock = clip(caseBlock, budget.cases)
        let caseWrapped = caseBlock.isEmpty ? "" : """
        <tone_ref>
        （只校准语气与长度，句子自己写，别照抄）
        \(caseBlock)
        </tone_ref>
        """

        var failBlock = (report?.failures ?? []).map { "\($0.id) \($0.name)" }.joined(separator: "；")
        failBlock = clip(failBlock, budget.failures)

        let few = fewShot.prefix(2).map { "她：\($0.0)\n我：\($0.1)" }.joined(separator: "\n")
        let fewClipped = budget.fewShot > 0 ? clip(few, budget.fewShot) : ""
        var rec = trimRecord(record, budget: budget.record)

        var parts = [
            sys,
            herText.isEmpty ? "" : "<her>\n\(herText)\n</her>",
            anchorBlock(anchors),
            caseWrapped,
            "<method>\n\(method)\n</method>",
            failBlock.isEmpty ? "" : "<watch>\n\(failBlock)\n</watch>",
            fewClipped.isEmpty ? "" : "<few>\n\(fewClipped)\n</few>",
            "<rules>\n\(rulesText)\n</rules>",
            "<record>\n\(rec)\n</record>",
            #"<out>只输出这一行 JSON：{"steady":"","push":"","pull_back":""}（稳 / 进 / 退 各一句，直接能发出去），不要解释、不要代码围栏、不要编号。</out>"#,
        ].filter { !$0.isEmpty }

        let cap = budget.system + budget.method + budget.cases + budget.failures
            + budget.record + budget.fewShot + budget.output + budget.overhead

        // 超限兜底：先砍语气参考 / few-shot → 再砍失误 → 最后缩记录窗口。方法层永不削。
        func assemble() -> String { parts.joined(separator: "\n\n") }
        var text = assemble()
        if approxTokens(text) > cap {
            parts = parts.filter { !$0.hasPrefix("<tone_ref>") && !$0.hasPrefix("<few>") }
            text = assemble()
        }
        if approxTokens(text) > cap {
            parts = parts.filter { !$0.hasPrefix("<watch>") }
            text = assemble()
        }
        var guardCount = 0
        while approxTokens(text) > cap, guardCount < 12 {
            guardCount += 1
            let over = approxTokens(text) - cap
            rec = trimRecord(record, budget: max(200, budget.record - over))
            if let i = parts.firstIndex(where: { $0.hasPrefix("<record>") }) {
                parts[i] = "<record>\n\(rec)\n</record>"
            }
            let next = assemble()
            if next == text { break }   // 记录已到下限，剩下的交给调用方
            text = next
        }
        return text
    }

    /// `<anchor>`：她这句里能直接接住的实词。三个档各要落到其中一个。
    static func anchorBlock(_ words: [String]) -> String {
        if words.isEmpty {
            // 短句（在吗 / 人呢 / 嗯）：没有实词可接。再叫它「落到她这句的事上」只会得到一句反问。
            return """
            <anchor>
            她这句里没有能接住的实词（是叫人 / 应声 / 催一下）。三档都不许提问（不许带问号，也不许用「吗」「呢」「吧」收尾）：steady 应声并交代你此刻在做什么；push 说一个具体的下一步动作；pull_back 说你此刻抽不开身、什么时候再找她。
            </anchor>
            """
        }
        return """
        <anchor>
        她这句里能直接接住的实词：\(words.joined(separator: " / "))
        steady 必须至少用到其中一个，用她原本的意思（原词，或直接指着同一件事），不许换个说法绕开；push / pull_back 也各要有一个词落在这些词上。
        </anchor>
        """
    }

    /// 方法层：这一局的全部判断依据。模型拿这个推，不是拿句子套。
    ///
    /// 未分类是常态（真实对话 86% 的句子命中不了 21 类意图），所以未分类分支
    /// 才是主力路径：按「说事 / 说感受 / 只是接话」三分，模型自己能判，不依赖分类器。
    ///
    /// strategy 只取前 3 条：143 条全塞会吃满 budget，把阶段动作与推进条件挤掉 ——
    /// 那两条比多三条策略重要得多。
    static func methodBlock(_ report: CoachReport) -> String {
        let intent = report.intents.first
        var out: [String] = []

        out.append("局面：" + (intent.map { "意图=\($0.code) \($0.name)" } ?? "意图=未分类")
                   + " / 阶段=\(report.stage.id) \(report.stage.name)"
                   + " / 兴趣分 \(report.score.raw)（\(report.score.band)）")

        // 她给了多少：放在最前 —— clip 从尾部截，放末尾会被砍掉，而这正是模型判投入度的唯一依据
        let last = report.lastHer
        let n = last.count
        let size = n <= 5 ? "很短（\(n) 字）" : (n <= 20 ? "中等（\(n) 字）" : "偏长（\(n) 字）")
        var gave: [String] = []
        if report.score.signals.contains(where: { $0.key == "self_disclose" }) {
            gave.append("她说了自己的事")
        }
        if report.score.signals.contains(where: { $0.key == "topic_extend" }) {
            gave.append("她主动延伸了话题")
        }
        if report.score.signals.contains(where: { $0.key == "chase_probe" }) {
            gave.append("她在催或质问——这是施压，不是关心，别按升温接")
        }
        out.append("她给了多少：\(size)，"
                   + (gave.isEmpty ? "只有这句话本身，没多给" : gave.joined(separator: "、")))
        out.append("她这句在做什么：\(intent?.herState ?? "按下面四类自己判")")
        out.append("她想要：\(intent?.wants ?? "接住她这句里的具体东西，别答她嘴上那个问题")")

        if let it = intent {
            if !it.strategy.isEmpty {
                out.append("怎么接：\(it.strategy.prefix(3).joined(separator: " → "))")
            }
            if !it.avoid.isEmpty {
                out.append("别做：\(it.avoid.prefix(4).joined(separator: " / "))")
            }
        } else {
            out.append("未分类是常态——21 类意图只覆盖强信号，日常句子大多在这里。别硬套模板，按下面四分自己判：")
            out.append("· 说事（有具体的人 / 事 / 时间）→ 接住这件事，补一个具体细节或画面，不提问")
            out.append("· 说感受（烦、累、委屈、开心、乱）→ 先站她这边一句，再给一个轻的出口，不追问原因")
            out.append("· 只是接话（嗯、哈哈、表情、几个字）→ 给一个画面或换话题，不提问，不硬找话")
            out.append("· 在顶你 / 设规矩（命令、挑刺、玩笑式贬你、抢你的话）→ 顶回去或顺着演，一句就够，不解释不道歉")
            out.append("别做：连环问 / 追问原因 / 把闲话当信号 / 用换个人也成立的通用话术")
        }

        if !report.stage.goal.isEmpty {
            out.append("这一阶段的目标：\(report.stage.goal)")
        }
        if !report.stage.actions.isEmpty {
            out.append("该做的动作：\(report.stage.actions.prefix(3).joined(separator: " / "))")
        }
        if !report.stage.advanceCondition.isEmpty {
            out.append("推进条件（不满足就别提下一档的事）：\(report.stage.advanceCondition)")
        }

        out.append("回复要贴着她这一句的具体内容——她提了什么人、什么事、什么情绪，就接那个，别给通用好听话。")
        return out.joined(separator: "\n")
    }

    /// 云端提示词（DeepSeek 等）：自然口语三条，不套本地 3B 的判定 / 重写链。
    static func cloudPrompt(her: String, record: [String], report: CoachReport?) -> String {
        let ctx = record.suffix(8).joined(separator: "\n")
        var hints: [String] = []
        if let r = report {
            if let i = r.intents.first { hints.append("\(i.name)：\(i.wants)") }
            hints.append("阶段 \(r.stage.id) \(r.stage.name)")
            if let a = r.stage.actions.first { hints.append(a) }
        }
        let hintText = hints.isEmpty ? "（无）" : hints.joined(separator: "｜")
        return """
        你是中文恋爱聊天教练，回她刚发的那一句。先看上下文，再说这三句话。

        <context>
        \(ctx)
        </context>

        她刚发：<her>\(her)</her>

        背景判断：\(hintText)

        写三条能直接复制发出去的中文回复，三选一用：
        - steady（接住）：顺着她这句接，具体回应她说的事，不推进、不提要求、不掉分。
        - push（推进）：往亲近/暧昧/见面方向走半步，要有一个具体的下一步动作或自然的一句撩。
        - pull_back（后撤）：说自己的一件具体小事，或轻轻收一下；不冷淡、不结束对话。

        硬要求（必须全部满足）：
        1. 三条角度真的不同，不能是同义改写；三条的开头两三个字不许相同，不要用她的原话开头。
        2. 每条不超过 30 字，口语，像微信里真人发的话；一句到两句。不加解释、不加引号、不编号。
        3. 用上她这句里的具体信息（时间/地点/人/事）；她没说过的事实不许编。
        4. 不追问、不查户口、不说教、不用客服腔（不许「我理解」「抱抱」「别难过」「加油」）。
        5. 不油腻、不押韵、不抖机灵、不用网络热词；称呼她时别用「老公」「老婆」「宝贝」（除非她先这么叫你）。
        6. 更早的话只是背景，只回她最后这一句。
        7. 先判断她这句是撒娇、试探、抱怨、还是随口聊，三条要对得上她的情绪。
        8. 不许编她没说过的事实（家人、职业、住址、经历、身体情况）；提自己的事就用平实的一句日常（在忙、刚做完某事），不许编家人和经历，也不许三条都用同一句日常套话垫场。
        9. push 要轻，不要油腻：不许「多护着你」「叫声老公」「想你了」这类；一个自然的邀约或一句带过的小撩就够了。
        10. pull_back 不许演（「手机放下又拿起来」这种），也不许说「先不聊了」「回头再说」「改天再聊」这类结束语；就平实说自己在忙的一件小事，或把话头轻轻收一下。

        只输出 JSON：{"steady":"...","push":"...","pull_back":"..."}
        """
    }

    static func clip(_ s: String, _ n: Int) -> String {
        n <= 0 ? "" : (s.count <= n ? s : String(s.prefix(n)) + "…")
    }

    static func lastHerLine(_ record: [String]) -> String {
        record.last(where: { $0.hasPrefix("她：") })?
            .replacingOccurrences(of: "她：", with: "") ?? record.last ?? ""
    }

    /// 轮级窗口：以她最后一句为锚，取最近 20 轮；单轮她 >60 / 我 >80 截断。
    static func trimRecord(_ record: [String], budget: Int) -> String {
        var lines = record.suffix(20).map { line -> String in
            let isHer = line.hasPrefix("她：")
            let limit = isHer ? 60 : 80
            return line.count <= limit ? line : String(line.prefix(limit)) + "…"
        }
        var text = lines.joined(separator: "\n")
        while approxTokens(text) > budget && lines.count > 4 {
            lines = Array(lines.dropFirst(4))
            text = "…省略…\n" + lines.joined(separator: "\n")
        }
        return text
    }
}
