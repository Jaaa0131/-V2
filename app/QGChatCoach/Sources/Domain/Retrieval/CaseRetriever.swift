import Foundation

/// 两段式检索。
///
/// 第一段：文档级 BM25（BM25Index.search，照搬 retrieve.py）。
/// 第二段：案例内滑窗定位 —— 把「她刚说的这句」映射到案例里的具体片段。
///   窗口 6 轮 / 步长 3 / 分数 = Σ idf(q∩窗内 token) / (1 + 0.0015 × 窗文本长度)。
///   与 design/poc/poc_check.py 的 best_window 同构，否则同一 query 在 App 与 PoC 上
///   会给出不同的 few-shot，提示词一致性就没法验。
struct Snippet {
    let caseID: String
    let source: String
    let text: String
    let score: Double
}

final class CaseRetriever {
    /// retrieve.py 的 FEATURE_HINTS，逐字复制
    static let featureHints: [(String, [String])] = [
        ("拒绝", ["不行", "不要", "不方便", "改天", "不了", "算了", "太晚"]),
        ("邀约", ["出来", "见个面", "吃个饭", "喝一杯", "来接你", "楼下"]),
        ("冷淡", ["嗯", "哦", "好", "随便", "再说吧"]),
        ("试探", ["你是不是", "你到底", "你多大", "你有女朋友", "你对谁都"]),
        ("主动", ["你在干嘛", "在吗", "睡了吗", "想你了"]),
        ("深夜", ["晚上", "半夜", "睡不着", "几点", "凌晨"]),
        ("暧昧", ["抱", "亲", "想你", "喜欢你", "想见你"]),
    ]

    private let index: BM25Index
    private let store: CaseStore

    init(index: BM25Index, store: CaseStore = .shared) {
        self.index = index
        self.store = store
    }

    func retrieve(_ query: String, topCases: Int = 3, topSnippets: Int = 2) -> [Snippet] {
        let docs = index.search(query, top: topCases)
        let q = Set(Tokenizer.tokens(query))
        var out: [Snippet] = []
        for d in docs {
            let turns = store.turns(of: d.doc.id)
            guard !turns.isEmpty else { continue }
            let (score, text) = bestWindow(turns: turns, q: q)
            guard !text.isEmpty else { continue }
            out.append(Snippet(caseID: d.doc.id, source: d.doc.source, text: text, score: score))
        }
        return out.sorted { $0.score > $1.score }.prefix(topSnippets).map { $0 }
    }

    private func bestWindow(turns: [Turn], q: Set<String>) -> (Double, String) {
        guard !turns.isEmpty else { return (0, "") }
        var best: (Double, String) = (0, "")
        var start = 0
        while start < turns.count {
            let end = min(start + 6, turns.count)
            let text = turns[start..<end]
                .map { ($0.side == "me" ? "我：" : "她：") + $0.text }
                .joined(separator: "\n")
            let toks = Set(Tokenizer.tokens(text))
            var sc = q.filter { toks.contains($0) }
                .reduce(0.0) { $0 + idfDefault($1) }
            sc /= (1 + 0.0015 * Double(text.count))
            // 召回到了案例却一个查询词都不重合（「在吗」这类全是虚词的短句）时，
            // 仍然要把窗口给出去：空片段等于这条案例白召回，语气参考整段消失。
            if best.text.isEmpty || sc > best.0 { best = (sc, text) }
            if end == turns.count { break }
            start += 3
        }
        return best
    }

    /// PoC 里对滑窗内未登录词用常数 1，这里保持一致
    private func idfDefault(_ token: String) -> Double {
        guard let nt = index.df[token], index.N > 0 else { return 1 }
        return log(1 + (Double(index.N) - Double(nt) + 0.5) / (Double(nt) + 0.5))
    }
}
