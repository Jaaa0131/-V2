import Foundation

/// 回复度量层 —— 与 Python 侧逐字同构的那批判定。
///
/// 全部来自 scripts/run_local_eval.py 与 scripts/gen_pipeline.py：
///   content_overlap / echoes_her / _same_as_her / is_soft_question / _has_mistake / extract_json
/// 这些不是「锦上添花的质检」，是 82% 贴率里那截「修复」的判据：
/// 判得不一样，重写就会多跑或少跑，成绩直接掉。
enum ReplyMetrics {
    /// run_local_eval._STOP_GRAMS：判「贴内容」时要剔掉的虚词二元组
    static let stopGrams: Set<String> = [
        "什么", "怎么", "这个", "那个", "我们", "你们", "他们", "可以", "就是", "不是",
        "没有", "一个", "自己", "时候", "现在", "知道", "觉得", "还是", "已经", "因为",
        "所以", "但是", "如果", "然后", "这样", "那样", "这么", "那么", "一点", "真的",
        "我不", "你不", "我是", "你是", "了吗", "的吧",
    ]

    /// run_local_eval.MISTAKE_PHRASES：把她情绪抢过来处理 = 失误
    static let mistakePhrases = [
        "没事吧", "怎么了", "别生气", "别难过", "我请你", "对不起",
        "不好意思", "你别多想", "我错了", "抱歉",
    ]

    /// gen_pipeline.SOFTQ 的两段：句尾虚词 + 把选择权推回去的成句
    private static let softTailVoid: Set<Character> = ["。", "！", "!", "…"]
    private static let softPhrases = ["可以吗", "行不行", "好不好", "要不要", "一起吧"]

    /// Python `re.sub(r"[^一-龥]", "", s)`
    static func cjkOnly(_ s: String) -> String {
        String(s.filter { ch in
            guard ch.unicodeScalars.count == 1, let v = ch.unicodeScalars.first?.value else { return false }
            return (0x4E00...0x9FFF).contains(v)
        })
    }

    /// Python `len(CJK.findall(s))`
    static func cjkCount(_ s: String) -> Int { cjkOnly(s).count }

    static func bigrams(_ s: String) -> [String] {
        let chars = Array(s)
        guard chars.count >= 2 else { return [] }
        return (0..<(chars.count - 1)).map { String(chars[$0...$0 + 1]) }
    }

    /// 回复与她这句是否有 ≥2 字实义重叠（二元组交集，剔虚词）
    static func contentOverlap(reply: String, her: String) -> Bool {
        let h = cjkOnly(her), r = cjkOnly(reply)
        guard h.count >= 2, r.count >= 2 else { return false }
        let inter = Set(bigrams(h)).intersection(Set(bigrams(r)))
        return !inter.subtracting(stopGrams).isEmpty
    }

    /// 纯复读：去掉标点后就是她整句
    static func sameAsHer(reply: String, her: String) -> Bool {
        let a = punctuationNorm(reply), b = punctuationNorm(her)
        return !b.isEmpty && a == b
    }

    /// 复读：连续照搬她原话前 6 个字（去空白）
    static func echoesHer(reply: String, her: String) -> Bool {
        let head = String(her.filter { !$0.isWhitespace }.prefix(6))
        guard !head.isEmpty else { return false }
        return reply.filter { !$0.isWhitespace }.contains(head)
    }

    /// 没问号但本质是把选择权推回去：「可以吗」「行不行」「一起吧」
    static func isSoftQuestion(_ txt: String) -> Bool {
        let t = txt.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return false }
        var chars = Array(t)
        while let last = chars.last, softTailVoid.contains(last) { chars.removeLast() }
        if let last = chars.last, "吗呢吧么".contains(last) { return true }
        return softPhrases.contains { t.contains($0) }
    }

    static func hasMistake(_ txt: String) -> Bool {
        mistakePhrases.contains { txt.contains($0) }
    }

    /// Python `_punct_norm`：去掉标点与空白
    static func punctuationNorm(_ s: String) -> String {
        String(s.filter { !punctSet.contains($0) && !$0.isWhitespace })
    }

    private static let punctSet: Set<Character> = Set("，。！？!?~～…、,.\"'“”‘’()（）:：;；—-")

    /// Python `_vals`：str 当一条，list 取非空 str
    static func vals(_ v: Any?) -> [String] {
        if let s = v as? String {
            return s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? [] : [s]
        }
        if let arr = v as? [Any] {
            return arr.compactMap { e in
                guard let s = e as? String,
                      !s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
                return s
            }
        }
        return []
    }

    /// 中文键归一（稳/进/退 → steady/push/pull_back）
    static func normKeys(_ obj: [String: Any]) -> [String: Any] {
        let alias = ["稳": "steady", "进": "push", "退": "pull_back",
                     "steady": "steady", "push": "push", "pull_back": "pull_back"]
        var out: [String: Any] = [:]
        for (k, v) in obj { out[alias[k] ?? k] = v }
        return out
    }

    /// Python `extract_json`：剥围栏、剥 think、取最外层大括号、容忍尾逗号
    static func extractObject(_ raw: String) -> [String: Any]? {
        guard !raw.isEmpty else { return nil }
        var s = raw.replacingOccurrences(of: "```json", with: "")
            .replacingOccurrences(of: "```", with: "")
        s = strippingThinkBlocks(s).trimmingCharacters(in: .whitespacesAndNewlines)
        guard let l = s.firstIndex(of: "{"), let r = s.lastIndex(of: "}"), l < r else { return nil }
        let json = String(s[l...r])
        if let obj = tryParse(json) { return obj }
        let fixed = removingTrailingCommas(json)
        return fixed == json ? nil : tryParse(fixed)
    }

    private static func tryParse(_ s: String) -> [String: Any]? {
        guard let d = s.data(using: .utf8),
              let o = try? JSONSerialization.jsonObject(with: d),
              let obj = o as? [String: Any] else { return nil }
        return obj
    }

    private static func strippingThinkBlocks(_ s: String) -> String {
        var out = s
        while let a = out.range(of: "<think"),
              let b = out.range(of: "</think", range: a.upperBound..<out.endIndex) {
            out.removeSubrange(a.lowerBound..<b.upperBound)
        }
        return out
    }

    /// Python `re.sub(r",\s*([}\]])", r"\1", s)`
    private static func removingTrailingCommas(_ s: String) -> String {
        guard let re = try? NSRegularExpression(pattern: ",\\s*([}\\]])") else { return s }
        let ns = s as NSString
        return re.stringByReplacingMatches(in: s, range: NSRange(location: 0, length: ns.length),
                                           withTemplate: "$1")
    }
}
