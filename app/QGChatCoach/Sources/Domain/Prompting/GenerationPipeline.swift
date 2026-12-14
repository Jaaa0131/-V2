import Foundation

/// 生成链 —— 与 scripts/gen_pipeline.py 的 `generate()` 同步。
///
/// 一次生成不是「一次调用」，是一段带判定的循环：
///   渲染提示词 → 模型出三条 → 逐档判复读 / 软问句 / 有没有贴住她 → 不合规重写 → 仍不合规就换规则兜底
/// Python 侧正是靠这段循环把净贴从「直接出」的六十几个百分点抬到 82%，所以它不是可选项。
///
/// 判定用的全部是 ReplyMetrics 里那批与 Python 逐字同构的函数 —— 判据一改，成绩就飘。
enum GenerationPipeline {
    static let bands = ["steady", "push", "pull_back"]
    /// 单档最多给两次重写（对应 Python 的 0.4 / 0.85 两跳）
    static let maxRepairGens = 4
    static let repairTokens = 120

    struct Draft {
        /// 三档最终文本，已按 bands 顺序
        var replies: [String]
        var byBand: [String: String]
        /// 实际发生过的修正，UI 与日志用；不参与判定
        var repairs: [String]
        /// 她用到的实词
        var anchors: [String]
        /// 主生成是否拿到了可解析的 JSON
        var parsedFirstPass: Bool
    }

    /// `send` 是注入的推理调用：`(prompt, maxTokens, temperature) -> 原始输出`。
    /// 抽出来是为了让 CI 能用 MockEngine 跑通整条链，真机上换成 llama.cpp 即可。
    static func generate(her: String,
                         record: [String],
                         report: CoachReport?,
                         snippets: [Snippet],
                         config: GenerationConfig,
                         index: ReplyPairSearch.Index?,
                         anchorsK: Int = 3,
                         ragK: Int = 3,
                         send: @escaping (String, Int, Double) async throws -> String) async -> Draft {
        let hits = index.map {
            ReplyPairSearch.search(her, k: ragK, intent: report?.intents.first?.code,
                                   band: nil, in: $0)
        } ?? []
        let anchorResult = AnchorExtractor.anchors(her, k: max(1, anchorsK), hits: hits, index: index)
        let words = anchorResult.words
        // 她这句没有实词（在吗 / 人呢）：没有可贴的内容，别用 overlap 卡死重写结果
        let needOverlap = !words.isEmpty

        let prompt = PromptAssembler.build(report: report, record: record, snippets: snippets,
                                           her: her, anchors: words)

        var sendsLeft = max(2, config.repairSends)
        var repairs: [String] = []

        func call(_ p: String, _ maxTokens: Int, _ temp: Double) async -> String {
            guard sendsLeft > 0 else { return "" }
            sendsLeft -= 1
            return (try? await send(p, maxTokens, temp)) ?? ""
        }

        let raw = await call(prompt, config.maxTokens, config.temperature)
        let parsedOpt = ReplyMetrics.extractObject(raw)
        let parsed = parsedOpt.map(ReplyMetrics.normKeys) ?? [:]
        var byBand: [String: String] = [:]
        for band in bands {
            let txt = ReplyMetrics.vals(parsed[band]).joined()
            if !txt.isEmpty { byBand[band] = txt }
        }

        for band in bands {
            guard var txt = byBand[band], !txt.isEmpty else { continue }

            // 1) 照搬她原话：换温度重写两跳，取第一条能解出来的
            if ReplyMetrics.echoesHer(reply: txt, her: her) {
                for temp in [0.4, 0.85] where sendsLeft > 0 {
                    let p = repairPromptEcho(her: her, band: band, words: words, record: record)
                    let out = await call(p, repairTokens, temp)
                    if let obj = ReplyMetrics.extractObject(out),
                       let cand = ReplyMetrics.vals(obj["reply"]).first, !cand.isEmpty {
                        txt = cand
                        repairs.append("\(band)：照搬了她的话，按温度 \(temp) 重写一次")
                        break
                    }
                }
            }

            // 2) 软问句 / 带问号 / 没贴住内容：同一温度重写一次
            let hasQuestion = txt.contains("?") || txt.contains("？")
            if hasQuestion || ReplyMetrics.isSoftQuestion(txt)
                || (needOverlap && !ReplyMetrics.contentOverlap(reply: txt, her: her)),
               sendsLeft > 0 {
                let wroteQuestion = hasQuestion || ReplyMetrics.isSoftQuestion(txt)
                let p = repairPrompt(her: her, band: band, words: words, record: record,
                                     softq: wroteQuestion)
                let out = await call(p, repairTokens, config.temperature)
                if let obj = ReplyMetrics.extractObject(out),
                   let cand = ReplyMetrics.vals(obj["reply"]).first, !cand.isEmpty {
                    let why = wroteQuestion ? "写成了问句" : "没贴住她那句"
                    txt = cand
                    repairs.append("\(band)：\(why)，重写一次")
                }
            }

            // 3) 还是复读：换成池子里那句固定的兜底（确定性，不随温度变）
            if ReplyMetrics.echoesHer(reply: txt, her: her) || ReplyMetrics.sameAsHer(reply: txt, her: her) {
                txt = ruleFallback(band: band, her: her, words: words)
                repairs.append("\(band)：重写后仍复读，换规则兜底句")
            }
            byBand[band] = txt
        }

        // 4) 空档兜底：模型少给一档时不许留空，用户要的是三个选择
        for band in bands where (byBand[band] ?? "").isEmpty {
            byBand[band] = ruleFallback(band: band, her: her, words: words)
            repairs.append("\(band)：模型没给，用规则兜底句")
        }

        let replies = bands.compactMap { byBand[$0] }
        return Draft(replies: replies, byBand: byBand, repairs: repairs,
                     anchors: words, parsedFirstPass: parsedOpt != nil)
    }

    // MARK: - 短句无实词时，三档各自该做什么（对应 gen_pipeline.NO_WORD_MUST）

    static func noWordMust(_ band: String) -> String {
        switch band {
        case "steady": return "她这句只是叫你 / 应声，没有实事：应声并交代你此刻在做什么"
        case "push": return "她这句只是叫你 / 应声，没有实事：说一个具体、现在就能做的下一步动作"
        default: return "她这句只是叫你 / 应声，没有实事：说你此刻抽不开身、什么时候再找她"
        }
    }

    // MARK: - 重写提示词（对应 gen_pipeline.repair_prompt / repair_prompt_echo）

    static func repairPrompt(her: String, band: String, words: [String],
                             record: [String], softq: Bool) -> String {
        let must = words.isEmpty
            ? noWordMust(band)
            : "必须出现「\(words.joined(separator: " / "))」里的至少一个词（用它的本来意思）"
        let softqLine = softq
            ? "刚才写成问句了：这一句必须是陈述句，句尾不许出现「吗」「呢」「吧」。"
            : ""
        let task = """
        <task>写 \(band) 这一档：\(PromptText.bandBrief[band] ?? "")。\(must)。≤40 字，一句完整的话，不许提问。不许照搬她那句里连续 5 个字，也不许把她的整句加个标点还回来。\(softqLine)</task>
        """
        return [
            PromptText.repairSystem,
            "<her>\(her)</her>",
            "<record>\n\(record.suffix(6).joined(separator: "\n"))\n</record>",
            task,
        ].joined(separator: "\n\n")
    }

    /// 不塞 her 原文：让她那一句消失，模型就没东西可抄。
    static func repairPromptEcho(her: String, band: String, words: [String],
                                 record: [String]) -> String {
        let cleaned = record.filter { !$0.hasPrefix("她：\(her)") }.suffix(6)
        let must = words.isEmpty
            ? noWordMust(band)
            : "必须出现「\(words.joined(separator: " / "))」里的至少一个词（用它的本来意思，换个角度说同一件事）"
        let task = """
        <task>她刚刚说的那句用到的词是：\(words.isEmpty ? "（无明显实词）" : words.joined(separator: " / "))。写 \(band) 这一档：\(PromptText.bandBrief[band] ?? "")。\(must)。≤40 字，一句完整的话，不许提问。不要重复她那个词本身，用同一件事的另一面接住。</task>
        """
        return [
            PromptText.repairSystem,
            "<record>\n\(cleaned.joined(separator: "\n"))\n</record>",
            task,
        ].joined(separator: "\n\n")
    }

    // MARK: - 规则兜底（对应 gen_pipeline.rule_fallback）

    static let ruleFallbackPool: [String: [String]] = [
        "steady": ["行，那就这么定。", "我知道了，这事记着。", "听起来还行。", "那就按这个来。", "好，我心里有数。"],
        "push": ["周末我想出去转转，你要不要一起。", "等我这阵忙完，找个地方吃顿好的。",
                 "下次见面我带你去看个东西，挺有意思的。", "我这周空一天出来，留给你。",
                 "有件小事想当面跟你说，见面聊。"],
        "pull_back": ["先不聊这个，我这边还有点事。", "让我想想，晚点再说。",
                      "今天状态不太好，改天细说。", "这事儿先放一放。", "我先把手上的事弄完。"],
    ]

    /// 先剔含实词的句子（免得变成复读），再按她这句的哈希固定选一句 —— 同样输入永远同样兜底。
    static func ruleFallback(band: String, her: String, words: [String]) -> String {
        let all = ruleFallbackPool[band] ?? ["嗯。"]
        var pool = all.filter { line in !words.contains(where: { line.contains($0) }) }
        if pool.isEmpty { pool = all }
        let hash = her.unicodeScalars.reduce(0) { $0 + Int($1.value) }
        return pool[hash % pool.count]
    }
}
