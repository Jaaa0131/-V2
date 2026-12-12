import Foundation

/// 知识库加载器：rules / weights / stages / failure_modes / case_index 全部来自 bundle。
/// 缺失任何一份都直接返回 nil，让 UI 显示「资源未打包」而不是静默降级到空规则
/// —— 空规则会给出「未分类 + 5 分」的假结论，比报错更糟。
struct KnowledgeBase {
    let intents: [Intent]
    let stages: [Stage]
    let modes: [FailureMode]
    let weights: SignalWeights
    let index: BM25Index
    let rules: [String: Any]

    static func load() -> KnowledgeBase? {
        func json(_ name: String) -> [String: Any]? {
            BundleResource.object(name, "json")
        }
        guard let r = json("rules"), let w = json("signal_weights"),
              let s = json("stages"), let f = json("failure_modes"),
              let idx = BM25Index.loadBundled() else { return nil }

        let intents = ((r["intents"] as? [[String: Any]]) ?? []).map { d in
            Intent(code: d["code"] as? String ?? "",
                   name: d["name"] as? String ?? "",
                   patterns: d["patterns"] as? [String] ?? [],
                   herState: d["her_state"] as? String ?? "",
                   wants: d["wants"] as? String ?? "",
                   strategy: d["strategy"] as? [String] ?? [],
                   lines: d["lines"] as? [String] ?? [],
                   avoid: d["avoid"] as? [String] ?? [])
        }
        let stages = ((s["stages"] as? [[String: Any]]) ?? []).map { d in
            Stage(id: d["id"] as? String ?? "",
                  name: d["name"] as? String ?? "",
                  goal: d["goal"] as? String ?? "",
                  actions: d["actions"] as? [String] ?? [],
                  advanceCondition: d["advance_condition"] as? String ?? "",
                  riskSignals: d["risk_signals"] as? [String] ?? [],
                  hold: d["hold"] as? String ?? "")
        }
        let modes = ((f["modes"] as? [[String: Any]]) ?? []).map { d in
            FailureMode(id: d["id"] as? String ?? "",
                        name: d["name"] as? String ?? "",
                        scene: d["scene"] as? String ?? "",
                        consequence: d["consequence"] as? String ?? "",
                        fix: d["fix"] as? String ?? "")
        }
        return KnowledgeBase(intents: intents, stages: stages, modes: modes,
                             weights: SignalWeights(json: w), index: idx, rules: r)
    }
}

/// CoachEngine —— 规则侧的完整管线。纯函数、无 I/O、无模型，可单测。
/// 顺序：parse → features → intents → score → stage → failures。
struct CoachEngine {
    let kb: KnowledgeBase

    func analyze(raw: String, hour: Int? = nil, plannedAction: String = "") -> CoachReport? {
        let t0 = Date()
        let turns = ChatParser.parse(raw)
        let hers = turns.filter { $0.side == "her" }
        guard !hers.isEmpty else { return nil }
        let last = hers.last!.text

        let feats = FeatureExtractor.extract(turns, hour: hour)
        let intents = IntentMatcher.match(last, rules: kb.intents)
        var sc = Scorer(weights: kb.weights).score(feats, hour: hour)
        let stage = StageJudge.judge(score: sc, intents: intents, features: feats, stages: kb.stages)
        let fails = FailureWatch.watch(text: last, plannedAction: plannedAction, modes: kb.modes)

        // 与 engine_ref.analyze 的收尾处理一致：阶段被意图压制时，分数档建议不能再说「可以推进」。
        // 四档全换 —— 只改「高」「中」会漏掉「中高」，而那一档原本写的就是「给一个小邀约试探」，
        // 恰恰是最不该在她在测你的时候出现的一句。
        if stage.why.contains("不推进") {
            sc = sc.withBandAction(EngineConfig.bandUnderPressure[sc.band] ?? sc.bandAction)
        }

        return CoachReport(
            createdAt: Date(),
            lastHer: last,
            score: sc,
            stage: stage,
            intents: intents,
            failures: fails,
            lines: intents.first?.lines.prefix(3).map { $0 } ?? [],
            stateNote: intents.first?.herState ?? "这句没落在 20 类里",
            unclassified: intents.isEmpty,
            engineName: "rules",
            elapsedMS: Int(Date().timeIntervalSince(t0) * 1000)
        )
    }
}
