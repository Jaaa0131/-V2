import Foundation

/// 文本归一：Python 侧 `_norm` / `_cjk_len` / `_is_question` 的逐字对应实现。
///
/// 为什么单独一个文件：这三件事在五个模块里都要用，任何一处实现分叉都会让
/// parity 失败，而失败信息只会说「第 37 条 intents 不同」，很难查。集中在这里，
/// 改一次全改。
enum TextNorm {
    /// 与 engine_ref.py 的 PUNCT 完全一致（顺序无关，是集合）
    static let punctuation: Set<Character> = Set("，。！？、,.!?~～ …·—\"'“”‘’()（）[]【】:：;；")

    static func isEmoji(_ c: Character) -> Bool {
        for s in c.unicodeScalars {
            let v = s.value
            if (0x1F300...0x1FAFF).contains(v) { return true }
            if (0x2600...0x27BF).contains(v) { return true }
            if v == 0xFE0F { return true }
        }
        return false
    }

    static func isCJK(_ c: Character) -> Bool {
        guard let v = c.unicodeScalars.first?.value, c.unicodeScalars.count == 1 else { return false }
        return (0x4E00...0x9FFF).contains(v)
    }

    /// 去标点 / 空白 / emoji
    static func norm(_ s: String) -> String {
        String(s.filter { !punctuation.contains($0) && !$0.isWhitespace && !isEmoji($0) })
    }

    /// 有效字数：去标点与空白后计数（emoji 计 1，与 Python 的逐字符计数一致）
    static func cjkLen(_ s: String) -> Int {
        s.filter { !punctuation.contains($0) && !$0.isWhitespace }.count
    }

    static func hasAny(_ s: String, _ words: [String]) -> Bool {
        words.contains { s.contains($0) }
    }

    static func isQuestion(_ s: String) -> Bool {
        if s.contains("?") || s.contains("？") { return true }
        return hasAny(s, ["吗", "呢", "什么", "怎么", "为什么", "哪", "谁", "几点", "多少", "是不是", "要不要", "啥"])
    }

    static func isNight(hour: Int?) -> Bool {
        guard let h = hour else { return false }
        return h >= EngineConfig.nightStartHour || h < EngineConfig.nightEndHour
    }

    /// CJK 二元组集合（用于 failure 匹配）
    static func bigrams(_ s: String) -> Set<String> {
        let chars = Array(s)
        guard chars.count >= 2 else { return [] }
        var out = Set<String>()
        for i in 0..<(chars.count - 1) {
            out.insert(String(chars[i...i + 1]))
        }
        return out
    }
}
