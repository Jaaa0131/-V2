import Foundation

// MARK: - 输入侧

/// 一轮对话。kind: talk=真实对话，note=讲师批注，slide=课件字幕。
/// 只有 talk 参与打分与检索 —— 这是 spec §10.3 那条 bug 的修法，别在别处放宽。
struct Turn: Codable, Identifiable, Hashable {
    var id = UUID()
    var side: String        // "me" / "her"
    var text: String
    var kind: String = "talk"
    var gapSeconds: Int = 0

    enum CodingKeys: String, CodingKey { case side, text, kind, gapSeconds }
}

// MARK: - 规则产物

struct Intent: Codable, Identifiable {
    var id: String { code }
    let code: String
    let name: String
    let patterns: [String]
    let herState: String
    let wants: String
    let strategy: [String]
    let lines: [String]
    let avoid: [String]
}

struct Stage: Codable, Identifiable {
    let id: String
    let name: String
    let goal: String
    let actions: [String]
    let advanceCondition: String
    let riskSignals: [String]
    let hold: String
}

struct FailureMode: Codable, Identifiable {
    let id: String
    let name: String
    let scene: String
    let consequence: String
    let fix: String
}

struct ScoreBand: Codable {
    let min: Double
    let label: String
    let action: String
}

struct ScoreResult: Codable {
    let raw: Double
    let band: String
    let bandAction: String
    let signalCount: Int
    let signals: [SignalHit]
    let notes: [String]

    /// 分数档建议与阶段必须说同一件事。
    /// 「8.7 分（高）→ 可以推进：给具体邀约」与「S3 她在评估，先立框架，不推进」
    /// 并排出现时，用户只会照那句更爽的执行 —— 所以阶段被意图压制时要换掉建议。
    func withBandAction(_ action: String) -> ScoreResult {
        ScoreResult(raw: raw, band: band, bandAction: action, signalCount: signalCount,
                    signals: signals, notes: notes)
    }
}

struct SignalHit: Codable {
    let kind: String    // pos / neg
    let key: String
    let weight: Double
}

struct StageVerdict: Codable {
    let id: String
    let name: String
    let goal: String
    let actions: [String]
    let why: String
    let advanceCondition: String
}

// MARK: - 输出契约（八段式）

/// App 只往模型要两样东西：三条回复 + 一句状态。其余七段全部由规则产出，
/// 这样模型退化（说胡话、跑偏、编造她说的话）不会污染打分与阶段判断。
struct CoachReport: Identifiable {
    var id = UUID()
    let createdAt: Date
    let lastHer: String
    let score: ScoreResult
    let stage: StageVerdict
    let intents: [Intent]
    let failures: [FailureMode]
    var lines: [String]          // 三条回复
    var stateNote: String        // 一句状态解释
    let unclassified: Bool
    var engineName: String       // mock / llama
    let elapsedMS: Int
}

/// 模型必须返回的结构。OutputValidator 校验不过就重试一次，再不过走 lines 兜底。
struct ModelReply: Codable {
    let replies: [String]
    let note: String

    enum CodingKeys: String, CodingKey { case replies, note }
}
