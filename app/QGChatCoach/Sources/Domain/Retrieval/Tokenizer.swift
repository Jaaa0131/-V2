import Foundation

/// 分词器 —— 必须与 scripts/build_index.py 的 `tokens()` 逐字同构。
///
/// CJK 取 run：单字 run 直接出单字，多字 run 出相邻二元组；英文取 [a-zA-Z]{2,} 并小写。
/// 这个分词器同时用于建索引与查询，任何改动都会让 BM25GoldenTests 与 retrieve.py 对不上。
enum Tokenizer {
    static func tokens(_ text: String) -> [String] {
        var out: [String] = []
        var run = ""
        func flush() {
            guard !run.isEmpty else { return }
            let chars = Array(run)
            if chars.count == 1 {
                out.append(run)
            } else {
                for i in 0..<(chars.count - 1) {
                    out.append(String(chars[i...i + 1]))
                }
            }
            run = ""
        }
        for ch in text {
            if TextNorm.isCJK(ch) {
                run.append(ch)
            } else {
                flush()
            }
        }
        flush()

        // 英文词
        var word = ""
        for ch in text {
            if ch.isASCII && ch.isLetter {
                word.append(ch)
            } else {
                if word.count >= 2 { out.append(word.lowercased()) }
                word = ""
            }
        }
        if word.count >= 2 { out.append(word.lowercased()) }
        return out
    }

    /// 查询词频
    static func qtf(_ text: String) -> [String: Int] {
        var d: [String: Int] = [:]
        for t in tokens(text) { d[t, default: 0] += 1 }
        return d
    }
}
