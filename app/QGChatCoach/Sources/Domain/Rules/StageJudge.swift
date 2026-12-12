import Foundation

/// ⑤ StageJudge —— 阶段判定。
///
/// 课程原文的 enter_signals 是给人读的句子，无法直接判。这里给出确定性映射，
/// 并且**明确标注来源是启发式**：UI 上会写「据分数与信号推断」，不冒充"课上说的"。
/// 这条边界很重要，否则用户会把 App 的判断当成课程结论。
enum StageJudge {
    /// 分数 → 默认阶段
    static let byScore: [(threshold: Double, stage: String)] = [
        (8, "S5"), (6, "S4"), (4, "S3"), (0, "S1"),
    ]

    static func judge(score: ScoreResult, intents: [Intent], features: Features,
                      stages: [Stage]) -> StageVerdict {
        let sid: String
        let why: String
        if features["invite_initiative"] {
            sid = "S6"
            why = "她主动提见面 → 直接进邀约判定"
        } else if let first = intents.first, first.code == "INVITE_DIRECT" {
            sid = "S6"
            why = "她直接给邀约 → 进邀约判定，落细节"
        } else if let first = intents.first, first.code == "INVITE_HINT" {
            sid = "S5"
            why = "她在暗示见面但没给时间 → 只配一次低门槛试探，不进正式邀约"
        } else if let first = intents.first,
                  ["REJECT", "VAGUE_DEFER", "COLD_BRIEF", "SILENCE"].contains(first.code) {
            sid = "S2"
            why = "命中 \(first.code) → 退回舒适感，不推进"
        } else if let first = intents.first,
                  ["SHIT_TEST", "BOUNDARY_TEST", "COMPLIMENT_TEST"].contains(first.code) {
            // 废测/挑衅/边界测试是「她在评估你」，正确位置在建立吸引与框架对抗。
            // 纯按分数走会让 8.7 分直接进 S6 邀约中 —— 她在测你，你却去约，最容易聊死。
            sid = "S3"
            why = "命中 \(first.code) → 她在评估，先立框架，不推进"
        } else if let first = intents.first, first.code == "JEALOUSY" {
            // 她在提别人（前任/别的男生）。这时候推进＝跟一个不在场的人争位置，
            // 无论分数多高都不该往前走。
            sid = "S3"
            why = "命中 \(first.code) → 她在提别人，不推进（此刻推进＝跟一个不在场的人争位置）"
        } else {
            sid = byScore.first { score.raw >= $0.threshold }?.stage ?? "S1"
            why = "分数 \(score.raw) → 取该档默认阶段"
        }
        let st = stages.first { $0.id == sid } ?? stages[0]
        return StageVerdict(id: st.id, name: st.name, goal: st.goal,
                            actions: Array(st.actions.prefix(3)), why: why,
                            advanceCondition: st.advanceCondition)
    }
}

/// ⑥ FailureWatch —— 失误预警。
///
/// 按 CJK 二元组交集计数（阈值 2）命中 name+scene。按字符集重叠会命中一堆无关条目
/// （「把废测当真」只因为都含「你」），实测噪声太大。
enum FailureWatch {
    static func watch(text: String, plannedAction: String, modes: [FailureMode]) -> [FailureMode] {
        let probe = TextNorm.norm(text + plannedAction)
        let grams = TextNorm.bigrams(probe)
        guard !grams.isEmpty else { return [] }
        var scored: [(Int, Int, FailureMode)] = []
        for (i, m) in modes.enumerated() {
            let blob = TextNorm.norm(m.name + m.scene)
            let n = grams.filter { blob.contains($0) }.count
            if n >= EngineConfig.failureBigramHits { scored.append((n, i, m)) }
        }
        scored.sort { $0.0 != $1.0 ? $0.0 > $1.0 : $0.1 < $1.1 }
        return scored.prefix(EngineConfig.maxFailures).map(\.2)
    }
}
