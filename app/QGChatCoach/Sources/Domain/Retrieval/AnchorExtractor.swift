import Foundation

/// 抓手抽取 —— scripts/retrieve_pairs.py 的 `anchors()` 逐行移植。
///
/// 这是 82% 贴率的主因：只给她原话里的实词，不给句子。
/// 三条回复必须各碰到其中一个词，模型就没法滑回「通用好听话」。
///
/// 两个证据决定排序：
///   1. pickup —— 历史上他的回复真的接住了这个词（管用过的实证）
///   2. idf    —— 这个词在本语料里多罕见（越罕见越具体）
enum AnchorExtractor {
    /// 纯虚字：出现在二元组里就整组作废
    static let void: Set<Character> = Set("的了呢吗吧啊嗯哦哈呀嘛")
    /// 合并成词后贴在词头/词尾的虚字：『我到家了』→『到家』
    static let leadVoid: Set<Character> = Set("我你他她它是在就都也还很太不没这那有要把被给对说起来去个着过")
    static let trailVoid: Set<Character> = Set("的了呢吗吧啊嗯哦哈呀嘛着我你在")
    /// 时间/程度泛词：落在回复里等于没说
    static let generic: Set<String> = [
        "今天", "明天", "昨天", "现在", "晚上", "早上", "刚刚", "刚才", "一下", "有点",
        "真的", "还是", "就是", "所以", "因为", "可以", "然后", "自己", "时候", "东西",
        "事情", "感觉", "觉得", "知道", "可能", "应该", "需要", "比较", "特别", "其实",
    ]
    /// 合并残渣判废用
    static let pureVoid: Set<Character> = Set("的了呢吗吧啊嗯哦哈呀嘛么是在有就都也还很太没这那个着过把被你和我他她它咱谁您")
    /// 整词全是功能字 → 不是实词
    static let funcChars: Set<Character> = Set("的了呢吗吧啊嗯哦哈呀嘛我你他她它是在有就都也还很太不没这那个着过把被给让对说会能要想去来上下")
    /// build_reply_pairs.STOP_GRAMS：检索与抓手共用的虚词二元组
    static let stopGrams: Set<String> = [
        "什么", "怎么", "这个", "那个", "我们", "你们", "他们", "可以", "就是", "不是",
        "没有", "一个", "自己", "时候", "现在", "知道", "觉得", "还是", "已经", "因为",
        "所以", "但是", "如果", "然后", "这样", "那样", "这么", "那么", "一点", "真的",
        "我不", "你不", "我是", "你是", "了吗", "的吧", "的话", "不是", "有点", "其实",
    ]
    static let maxWord = 6

    struct Result {
        let words: [String]
        let pickup: [String: Int]
        let nCandidates: Int
    }

    static func isCJK(_ c: Character) -> Bool {
        guard c.unicodeScalars.count == 1, let v = c.unicodeScalars.first?.value else { return false }
        return (0x4E00...0x9FFF).contains(v)
    }

    static func cjkRuns(_ text: String) -> [String] {
        var out: [String] = []
        var run = ""
        for ch in text {
            if isCJK(ch) {
                run.append(ch)
            } else if !run.isEmpty {
                out.append(run); run = ""
            }
        }
        if !run.isEmpty { out.append(run) }
        return out
    }

    static func contentRatio(_ w: String) -> Double {
        let total = max(1, w.count)
        return Double(w.filter { !pureVoid.contains($0) }.count) / Double(total)
    }

    static func clean(_ w: String) -> String {
        var chars = Array(w)
        while chars.count > 2, let f = chars.first, leadVoid.contains(f) { chars.removeFirst() }
        while chars.count > 2, let l = chars.last, trailVoid.contains(l) { chars.removeLast() }
        return String(chars)
    }

    /// 相邻保留的 bigram 合并成词：『加班』+『班到』→『加班到』
    static func merge(_ run: String, keepAt: Set<Int>) -> [String] {
        let chars = Array(run)
        guard chars.count >= 2 else { return [] }
        var words: [String] = []
        var i = 0
        while i < chars.count - 1 {
            if keepAt.contains(i) {
                var j = i
                while j + 1 < chars.count - 1 && keepAt.contains(j + 1) { j += 1 }
                let w = clean(String(chars[i...j + 1]))
                if w.count >= 2 && !Set(w).isSubset(of: funcChars) { words.append(w) }
                i = j + 1
            } else {
                i += 1
            }
        }
        return words
    }

    static func anchors(_ text: String, k: Int = 3, hits: [ReplyPairSearch.Hit] = [],
                        index: ReplyPairSearch.Index?) -> Result {
        let adf = index?.anchorDf ?? [:]
        // 不能用 `Set(adf.keys).union(index?.df.keys ?? [])`：`?? []` 推不出 Dictionary.Keys，
        // 编译器会把它当成 [Any]，报 cannot convert '[Any]' to 'Dictionary<String, Int>.Keys'。
        var known = Set(adf.keys)
        if let df = index?.df { known.formUnion(df.keys) }
        let n = Double(index?.anchorCorpusDocs ?? 1)

        var words: [String] = []
        for run in cjkRuns(text) {
            var keepAt = Set<Int>()
            let chars = Array(run)
            if chars.count >= 2 {
                for i in 0..<(chars.count - 1) {
                    let gram = String(chars[i...i + 1])
                    if known.contains(gram), !stopGrams.contains(gram),
                       Set(gram).intersection(void).isEmpty {
                        keepAt.insert(i)
                    }
                }
            }
            words.append(contentsOf: merge(run, keepAt: keepAt))
        }

        var pickup: [String: Int] = [:]
        for h in hits.prefix(3) {
            for w in words where h.reply.contains(w) {
                pickup[w, default: 0] += 1
            }
        }

        func idfOf(_ w: String) -> Double {
            var d = adf[w]
            if d == nil {
                let chars = Array(w)
                var sum = 0
                if chars.count >= 2 {
                    for i in 0..<(chars.count - 1) { sum += adf[String(chars[i...i + 1])] ?? 0 }
                }
                d = sum > 0 ? sum : 1
            }
            return log(1 + n / (Double(d ?? 1) + 1))
        }

        let minIdf = log(1 + n / 60)   // 出现超过语料 1/60 的词不算「具体细节」
        let candidates = words.filter { w in
            guard (2...maxWord).contains(w.count),
                  !generic.contains(w),
                  let f = w.first, !leadVoid.contains(f),
                  contentRatio(w) >= 0.8 else { return false }
            return idfOf(w) >= minIdf
        }

        // 排序：pickup 降序 → idf 降序 → 原序（Python 的稳定排序）
        let ordered = candidates.enumerated().sorted { a, b in
            let pa = pickup[a.element] ?? 0, pb = pickup[b.element] ?? 0
            if pa != pb { return pa > pb }
            let ia = idfOf(a.element), ib = idfOf(b.element)
            if ia != ib { return ia > ib }
            return a.offset < b.offset
        }.map(\.element)

        var kept: [String] = []
        for w in ordered {
            if kept.contains(where: { $0.contains(w) || w.contains($0) }) { continue }
            kept.append(w)
            if kept.count >= k { break }
        }
        return Result(words: kept,
                      pickup: Dictionary(uniqueKeysWithValues: kept.compactMap { w in
                          pickup[w].map { (w, $0) }
                      }),
                      nCandidates: candidates.count)
    }
}
