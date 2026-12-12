import Foundation

/// 输出校验 —— 模型说错话的最后一道闸。
///
/// 两道关：
///   1. 结构关：必须是 {"steady":"…","push":"…","pull_back":"…"}，缺一条就重试。
///   2. 实体关：回复里出现的「专有名词性片段」必须能在输入记录或 KB 台词库里找到，
///      否则判幻觉（她没说过的人名/地名/数字，模型最爱编）。
/// 两关都过不去 → 用 rules.json 的 lines 兜底，永远有可用输出。
///
/// 实体关刻意收紧在「连续 2–4 个汉字且不像常用词」上，宁可漏判也不误杀：
/// 误杀会让一条本来正确的回复被丢掉，代价比放过一次轻幻觉高。
enum OutputValidator {
    struct Result {
        let reply: ModelReply
        let repaired: Bool
        let rejectedEntities: [String]
    }

    static func parse(_ raw: String, allowed: Set<String>) -> Result? {
        guard let jsonText = extractJSON(raw),
              let data = jsonText.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
        else { return nil }

        let note = obj["note"] as? String ?? ""
        // 现行契约：{"steady":"…","push":"…","pull_back":"…"}（与 scripts/preview_prompt.py 一致）
        // 旧契约 {"replies":[{tone,text}]} 作为兜底解析，历史录音回放还能对上。
        var replies: [String] = ["steady", "push", "pull_back"].compactMap { obj[$0] as? String }
        if replies.count < 3 {
            if let arr = obj["replies"] as? [[String: Any]] {
                replies = arr.compactMap { $0["text"] as? String }
            } else if let arr = obj["replies"] as? [String] {
                replies = arr
            }
        }
        guard replies.count >= 3 else { return nil }

        var rejected: [String] = []
        let cleaned = replies.prefix(3).map { r -> String in
            let bad = unknownEntities(r, allowed: allowed)
            if bad.isEmpty { return r }
            rejected.append(contentsOf: bad)
            return strip(bad, from: r)
        }
        let fixed = cleaned.filter { !$0.isEmpty }
        guard fixed.count >= 3 else { return nil }
        return Result(reply: ModelReply(replies: Array(fixed.prefix(3)), note: note),
                      repaired: !rejected.isEmpty, rejectedEntities: rejected)
    }

    /// 模型常在 JSON 前后加解释或 ```json 围栏
    static func extractJSON(_ raw: String) -> String? {
        if let f = raw.range(of: "```json") {
            let rest = raw[f.upperBound...]
            if let end = rest.range(of: "```") { return String(rest[..<end.lowerBound]) }
        }
        if let s = raw.firstIndex(of: "{"), let e = raw.lastIndex(of: "}"), s < e {
            return String(raw[s...e])
        }
        return nil
    }

    /// 允许集合 = 输入记录的全部二字 token ∪ KB 台词库 token。
    /// 用 bigram 而不是整词：中文没有空格，整词边界不可靠。
    static func allowedEntities(record: [String], kbLines: [String]) -> Set<String> {
        var s = Set<String>()
        for line in record + kbLines {
            s.formUnion(TextNorm.bigrams(TextNorm.norm(line)))
        }
        return s
    }

    /// 找出「编造的人名」：形如「某某说」「某某问」的 2–3 字人名。
    ///
    /// 为什么不用「整段未知 bigram」一刀切：正常回复里的动词与口语词几乎都进不了白名单，
    /// 那样会把好句子整句削光（漏判代价远低于误杀，见文件头）。所以只认最像人名的结构：
    /// 连续 2–3 个汉字紧接一个「说话类」动词，且名字的 bigram 在白名单里一个都找不到，
    /// 且名字里不含「我你他她这那的了吗呢」这类虚字 —— 后者是「吃饭补回来」「问你要不要」
    /// 这种正常句子的高频特征，放进来就会误杀。
    static func unknownEntities(_ reply: String, allowed: Set<String>) -> [String] {
        guard let re = try? NSRegularExpression(pattern: "(\\p{Han}{2,3})(说|问|叫|答)") else {
            return []
        }
        let ns = reply as NSString
        var out: [String] = []
        for m in re.matches(in: reply, range: NSRange(location: 0, length: ns.length)) {
            let whole = ns.substring(with: m.range)
            let name = ns.substring(with: m.range(at: 1))
            if name.contains(where: { functionChars.contains($0) }) { continue }
            let grams = TextNorm.bigrams(TextNorm.norm(name))
            let known = grams.contains { allowed.contains($0) }
            if !known { out.append(whole) }
        }
        return out
    }

    /// 出现在正常句子里、但不会出现在人名里的字
    private static let functionChars: Set<Character> = Set("我你他她它们这那哪谁什么怎的了呢吧吗啊哦嗯是在有不就都也还没会能要想去来点个")

    static func strip(_ entities: [String], from reply: String) -> String {
        var s = reply
        for e in entities { s = s.replacingOccurrences(of: e, with: "") }
        return s.trimmingCharacters(in: .whitespacesAndNewlines)
    }
}
