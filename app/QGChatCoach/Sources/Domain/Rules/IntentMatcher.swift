import Foundation

/// ③ IntentMatcher —— pattern 匹配分三档，短词不做子串。
///
/// rules.json 里有「嗯」「哦」「啊」「在」「行」「几点」这种 1–2 字 pattern。
/// 直接子串匹配会让「是啊，不过总算忙完了」命中 COLD_BRIEF（含「啊」），
/// 一段正常对话被判定为冷淡敷衍 —— 这是实测踩到的误伤。Python 侧三档规则与此一致。
///
/// - 纯语气词（FILLER_CHARS 里的字组成的 pattern）：整句相等，或以它开头且残留 ≤ fillerTailMax。
///   「嗯 你也是」「嗯嗯」「哦哦好的」都算敷衍 —— 她多打几个字也还是没进场；
///   而「嗯，我今天加班到十点」残留 9 字，不算。
/// - 其它 1–2 字 pattern（在/行/好的/随便/都可以）：只认整句相等。
///   「在干嘛」不能因为以「在」开头就判成冷淡 —— 那是她在问我。
/// - ≥3 字：子串。
enum IntentMatcher {
    static func match(_ text: String, rules: [Intent]) -> [Intent] {
        let body = TextNorm.norm(text)
        var hits: [(n: Int, i: Int, it: Intent)] = []
        for (i, it) in rules.enumerated() {
            var n = 0
            for p in it.patterns {
                let pn = TextNorm.norm(p)
                if pn.isEmpty { continue }
                if pn.count == 1 {
                    // 单字只认整句。「在干嘛」不能因为以「在」开头就判冷淡 —— 那是她在问我。
                    // 例外：语气字（嗯/哦/啊）允许前缀，「嗯 你也是」仍是敷衍。
                    if body == pn {
                        n += 1
                    } else if EngineConfig.fillerChars.contains(pn.first!),
                              body.hasPrefix(pn),
                              body.count <= pn.count + EngineConfig.fillerTailMax {
                        n += 1
                    }
                } else if pn.count == 2 {
                    if body == pn {
                        n += 1
                    } else if EngineConfig.exactOnly2.contains(pn) {
                        // 只认整句。「受不了」含「不了」、「街上随便找个」含「随便」——
                        // 子串会把两个完全不同的意思吃成同一类（实测：心脏受不了 判成 REJECT）。
                    } else if pn.allSatisfy({ EngineConfig.fillerChars.contains($0) }) {
                        // 双字语气词（嗯嗯、哦哦）：前缀 + 残留短也算
                        if body.hasPrefix(pn),
                           body.count <= pn.count + EngineConfig.fillerTailMax {
                            n += 1
                        }
                    } else if body.contains(pn) {
                        // 双字实义词（委屈、好累、难过）必须走子串 ——
                        // 按「≤2 只认整句」会把情绪词全废掉，实测「委屈哭了」判不出来。
                        n += 1
                    }
                } else if body.contains(pn) {
                    n += 1
                }
            }
            if n > 0 { hits.append((n, i, it)) }
        }
        hits.sort { lhs, rhs in
            lhs.n != rhs.n ? lhs.n > rhs.n : lhs.i < rhs.i
        }
        let picked = hits.prefix(EngineConfig.maxIntents).map(\.it)
        if !picked.isEmpty { return picked }
        // 兜底：pattern 全没命中，但有实质内容 → 中性接话。
        // 50 条真实口语评测里 94% 落在这里 —— 靠 pattern 认不出真实口语，
        // 意图判定这一层最终要交给模型，这里只保证不把正常聊天判成冷淡。
        guard hasSubstance(body) else { return [] }
        if let nt = rules.first(where: { $0.code == "NEUTRAL_TALK" }) { return [nt] }
        return []
    }

    /// 有实质内容：非空、长度 ≥ 2、不全是语气字。
    /// 「嗯」「哦」没有实质内容，「我想养猫」有。
    static func hasSubstance(_ body: String) -> Bool {
        guard body.count >= 2 else { return false }
        return body.contains { !EngineConfig.fillerChars.contains($0) }
    }
}
