import Foundation

/// ④ Scorer —— base 5 + Σ权重 + overrides → band。
/// 分数必须可解释：每个信号都带权重返回，UI 直接列出来当证据。
struct Scorer {
    let weights: SignalWeights

    func score(_ f: Features, hour: Int?) -> ScoreResult {
        var s = weights.base
        var signals: [SignalHit] = []
        for (k, w) in weights.pos where f[k] {
            // 催/质问也是问句，但它是施压不是兴趣：chase_probe 在场时 ask_back 不计分
            if k == "ask_back" && f["chase_probe"] { continue }
            s += w
            signals.append(SignalHit(kind: "pos", key: k, weight: w))
        }
        for (k, w) in weights.neg where f[k] {
            s += w
            signals.append(SignalHit(kind: "neg", key: k, weight: w))
        }

        var notes: [String] = []
        if f["invite_initiative"] {
            s += EngineConfig.inviteBonus
            notes.append("invite_initiative → +2")
        }
        if f["self_disclose"] && f["reply_length"] {
            s += EngineConfig.resonanceBonus
            notes.append("self_disclose+reply_length 共振 → +0.5")
        }
        if f["excuse_stack"] && f["read_no_reply"] && s > EngineConfig.excuseCap {
            s = EngineConfig.excuseCap
            notes.append("excuse_stack+read_no_reply → 封顶 3")
        }

        let raw = (s * 100).rounded() / 100
        var band = weights.bands.first { raw >= $0.min } ?? weights.bands[weights.bands.count - 1]
        var label = band.label
        var action = band.action
        if TextNorm.isNight(hour: hour) && EngineConfig.nightDowngrade,
           let idx = weights.bands.firstIndex(where: { $0.label == band.label }),
           idx + 1 < weights.bands.count {
            band = weights.bands[idx + 1]
            label = band.label
            action = band.action
            notes.append("深夜 → 降一档")
        }
        let top = signals.sorted { abs($0.weight) > abs($1.weight) }.prefix(5)
        return ScoreResult(raw: raw, band: label, bandAction: action,
                           signalCount: signals.count, signals: Array(top), notes: notes)
    }
}

struct SignalWeights {
    let base: Double
    let pos: [(String, Double)]
    let neg: [(String, Double)]
    let bands: [ScoreBand]

    init(json: [String: Any]) {
        base = (json["base"] as? Double) ?? 5
        func pairs(_ key: String) -> [(String, Double)] {
            guard let d = json[key] as? [String: Any] else { return [] }
            return d.compactMap { k, v in (v as? Double).map { (k, $0) } }
                .sorted { $0.0 < $1.0 }   // 字典序，保证两侧遍历顺序一致
        }
        pos = pairs("pos")
        neg = pairs("neg")
        let rawBands = (json["score_bands"] as? [[String: Any]]) ?? []
        bands = rawBands.compactMap { b in
            guard let m = b["min"] as? Double, let l = b["label"] as? String,
                  let a = b["action"] as? String else { return nil }
            return ScoreBand(min: m, label: l, action: a)
        }
    }
}
