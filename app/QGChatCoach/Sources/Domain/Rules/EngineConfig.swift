import Foundation

/// 与 scripts/engine_ref.py 的 TH 逐字对应。
///
/// 改这里的任何数字之前，先改 Python、重跑 `gen_engine_fixtures.py`。
/// Swift 单测 EngineParityTests 会拿 engine_fixtures.json 逐字段比对，
/// 两边不同步 → CI（github/workflows/ios.yml）红。
enum EngineConfig {
    static let longReplyChars = 12
    static let extendReplyChars = 8
    static let shortReplyChars = 4
    static let oneWordMax = 2
    static let windowTurns = 6
    static let fadeGapSeconds = 3 * 3600
    static let nightStartHour = 23
    static let nightEndHour = 3
    static let maxIntents = 2
    static let maxFailures = 3
    static let failureBigramHits = 2
    static let excuseCap = 3.0
    static let inviteBonus = 2.0
    static let resonanceBonus = 0.5
    static let nightDowngrade = true
    static let fillerTailMax = 4

    /// 纯语气词集合 —— 这些字组成的短 pattern 允许「开头命中 + 少量残留」。
    /// 故意不放「在」「行」「好」：「在干嘛」以「在」开头，但那是她在问我，不是敷衍。
    static let fillerChars: Set<Character> = Set("嗯哦啊呃噢哈嘿唉额唔呀")

    /// 这几个 2 字词只认整句相等。必须与 engine_ref.EXACT_ONLY 一致。
    /// 子串匹配会把「受不了」吃成「不了」、「街上随便找个」吃成「随便」——
    /// 两个完全不同的意思被判成同一类。
    static let exactOnly2: Set<String> = ["不了", "随便", "都可以", "行了", "好的", "行", "在"]

    /// BM25 参数，必须与 build_index.py 一致
    static let k1 = 1.5
    static let b = 0.75

    /// 阶段被意图压制时，分数档建议的替换文案。必须与 engine_ref.BAND_UNDER_PRESSURE 逐字一致。
    static let bandUnderPressure: [String: String] = [
        "高": "分数高但被意图压制 → 先立框架，别约",
        "中高": "分数不低，但她这局是主导方 → 别发起邀约，先把框架立住",
        "中": "先稳住当前档位，不推进",
        "低": "降频，只保留低频重启；这局不推进",
    ]
}
