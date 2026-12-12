import XCTest
@testable import QGChatCoach

/// 规则引擎对拍：Swift 实现 vs Python `engine_ref.py` 产出的 79 条 fixtures。
///
/// 这是整个 App 的地基测试 —— 分数、意图、阶段、失败模式任何一项与 Python 侧不一致，
/// 用户看到的报告就与课程结论脱钩。fixtures 由 `scripts/gen_engine_fixtures.py` 生成，
/// Python 侧改动后必须重新生成（`--check` 模式会提醒）。
final class EngineParityTests: XCTestCase {

    struct FixtureFile: Decodable {
        let version: String
        let engine: String
        let cases: [Case]
    }

    struct Case: Decodable {
        let id: String
        let raw: String
        let hour: Int?
        let action: String
        let expect: Expect

        enum CodingKeys: String, CodingKey { case id, raw, hour, action, expect }
    }

    struct Expect: Decodable {
        let scoreRaw: Double
        let band: String
        let bandAction: String
        let stage: String
        let intents: [String]
        let failures: [String]
        let features: [String: Bool]
        let lastHer: String

        enum CodingKeys: String, CodingKey {
            case scoreRaw = "score_raw"
            case bandAction = "band_action"
            case band, stage, intents, failures, features
            case lastHer = "last_her"
        }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            scoreRaw = try c.decode(Double.self, forKey: .scoreRaw)
            band = try c.decode(String.self, forKey: .band)
            bandAction = try c.decode(String.self, forKey: .bandAction)
            stage = try c.decode(String.self, forKey: .stage)
            intents = try c.decode([String].self, forKey: .intents)
            failures = try c.decode([String].self, forKey: .failures)
            features = try c.decode([String: Bool].self, forKey: .features)
            lastHer = try c.decode(String.self, forKey: .lastHer)
        }
    }

    private var engine: CoachEngine!

    override func setUpWithError() throws {
        let kb = try XCTUnwrap(KnowledgeBase.load(), "知识库资源未打进 bundle")
        engine = CoachEngine(kb: kb)
    }

    /// xcodegen 可能把 Tests/Fixtures 平铺进 bundle 根，也可能保留 Fixtures/ 子目录 ——
    /// 两种都试，避免首跑因为「文件明明在、就是找不到」浪费一轮。
    private static func fixtureURL(_ name: String) -> URL? {
        let b = Bundle(for: Self.self)
        return b.url(forResource: name, withExtension: "json")
            ?? b.url(forResource: name, withExtension: "json", subdirectory: "Fixtures")
            ?? b.url(forResource: name, withExtension: "json", subdirectory: "Tests/Fixtures")
    }

    private func fixtures() throws -> FixtureFile {
        let url = try XCTUnwrap(
            Self.fixtureURL("engine_fixtures"),
            "engine_fixtures.json 不在测试 bundle 里（查了根 / Fixtures / Tests-Fixtures 三处）"
        )
        return try JSONDecoder().decode(FixtureFile.self, from: Data(contentsOf: url))
    }

    func testFixturesCoverage() throws {
        let f = try fixtures()
        XCTAssertGreaterThanOrEqual(f.cases.count, 60, "边界样本少于 60 条，回归覆盖面不够")
        let covered = Set(f.cases.flatMap { $0.expect.intents })
        XCTAssertGreaterThanOrEqual(covered.count, 15, "意图覆盖不足：只覆盖 \(covered.count) 类")
    }

    func testScoreIntentStageParity() throws {
        let f = try fixtures()
        var failures: [String] = []

        for c in f.cases {
            guard let rep = engine.analyze(raw: c.raw, hour: c.hour, plannedAction: c.action) else {
                failures.append("\(c.id) «\(c.raw)»: analyze 返回 nil")
                continue
            }
            if rep.lastHer != c.expect.lastHer {
                failures.append("\(c.id): last_her 「\(rep.lastHer)」≠「\(c.expect.lastHer)」")
            }
            let gotIntents = rep.intents.map(\.code)
            if gotIntents != c.expect.intents {
                failures.append("\(c.id) «\(c.raw)»: intents \(gotIntents) ≠ \(c.expect.intents)")
            }
            if rep.stage.id != c.expect.stage {
                failures.append("\(c.id) «\(c.raw)»: stage \(rep.stage.id) ≠ \(c.expect.stage)")
            }
            if abs(rep.score.raw - c.expect.scoreRaw) > 0.011 {
                failures.append("\(c.id) «\(c.raw)»: score \(rep.score.raw) ≠ \(c.expect.scoreRaw)")
            }
            if rep.score.band != c.expect.band {
                failures.append("\(c.id) «\(c.raw)»: band \(rep.score.band) ≠ \(c.expect.band)")
            }
            // bandAction 是「她在这局是不是主导方」的外显结论。差一句，报告就会同时说
            //「先立框架，别约」和「给一个小邀约试探」—— 用户只会照后者执行。
            if rep.score.bandAction != c.expect.bandAction {
                failures.append("\(c.id) «\(c.raw)»: band_action「\(rep.score.bandAction)」≠「\(c.expect.bandAction)」")
            }
            let gotFails = rep.failures.map(\.id)
            if gotFails != c.expect.failures {
                failures.append("\(c.id) «\(c.raw)»: failures \(gotFails) ≠ \(c.expect.failures)")
            }
        }

        XCTAssertTrue(failures.isEmpty, "对拍不一致 \(failures.count) 条：\n" + failures.prefix(12).joined(separator: "\n"))
    }

    func testFeatureParity() throws {
        let f = try fixtures()
        var bad: [String] = []

        for c in f.cases {
            let turns = ChatParser.parse(c.raw)
            let feats = FeatureExtractor.extract(turns, hour: c.hour)
            let want = Set(c.expect.features.filter { $0.value }.keys)
            let got = Set(feats.activeKeys)
            if want != got {
                let missing = want.subtracting(got).sorted()
                let extra = got.subtracting(want).sorted()
                bad.append("\(c.id) «\(c.raw)»: 缺 \(missing) 多 \(extra)")
            }
        }

        XCTAssertTrue(bad.isEmpty, "特征不一致 \(bad.count) 条：\n" + bad.prefix(10).joined(separator: "\n"))
    }

    /// 阈值表必须与 fixtures 里记录的 Python 侧 TH 一致 —— 手抄 15 个数很容易错一位。
    func testThresholdTableMatchesFixture() throws {
        let url = try XCTUnwrap(Self.fixtureURL("engine_fixtures"))
        let obj = try XCTUnwrap(
            JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        let th = try XCTUnwrap(obj["th"] as? [String: Any])

        XCTAssertEqual(th["long_reply_chars"] as? Int, EngineConfig.longReplyChars)
        XCTAssertEqual(th["extend_reply_chars"] as? Int, EngineConfig.extendReplyChars)
        XCTAssertEqual(th["short_reply_chars"] as? Int, EngineConfig.shortReplyChars)
        XCTAssertEqual(th["one_word_max"] as? Int, EngineConfig.oneWordMax)
        XCTAssertEqual(th["window_turns"] as? Int, EngineConfig.windowTurns)
        XCTAssertEqual(th["fade_gap_seconds"] as? Int, EngineConfig.fadeGapSeconds)
        XCTAssertEqual(th["night_start_hour"] as? Int, EngineConfig.nightStartHour)
        XCTAssertEqual(th["night_end_hour"] as? Int, EngineConfig.nightEndHour)
        XCTAssertEqual(th["max_intents"] as? Int, EngineConfig.maxIntents)
        XCTAssertEqual(th["max_failures"] as? Int, EngineConfig.maxFailures)
        XCTAssertEqual(th["failure_bigram_hits"] as? Int, EngineConfig.failureBigramHits)
        XCTAssertEqual(th["filler_tail_max"] as? Int, EngineConfig.fillerTailMax)

        // 浮点必须按 Double 解 —— JSON 里 3.0 会被解析成 Double，用 `as? Int` 会静默得到 nil，
        // 然后 XCTAssertEqual(nil, 3.0) 失败并给出一条看不出原因的错。
        XCTAssertEqual(th["excuse_cap"] as? Double ?? -1, EngineConfig.excuseCap, accuracy: 1e-9)
        XCTAssertEqual(th["invite_bonus"] as? Double ?? -1, EngineConfig.inviteBonus, accuracy: 1e-9)
        XCTAssertEqual(th["resonance_bonus"] as? Double ?? -1, EngineConfig.resonanceBonus, accuracy: 1e-9)
        XCTAssertEqual(th["night_downgrade"] as? Bool, EngineConfig.nightDowngrade)

        // 16 个键对齐检查：上面逐条断言若因为键改名而全部跳过，这条兜底会红。
        XCTAssertEqual(th.count, 16, "TH 键数变了 —— 上面逐条断言可能已与实际表脱节")
    }

    /// 短 pattern 的三档匹配必须与 Python 一致（语气词开头命中 / 其它 1–2 字只认整句）。
    /// 这一条无法由 fixtures 完全覆盖：它要的是「不误伤」的反例。
    func testShortPatternFillerRules() throws {
        let kb = try XCTUnwrap(KnowledgeBase.load(), "知识库资源未打进 bundle")
        func intents(_ text: String) -> [String] {
            IntentMatcher.match(text, rules: kb.intents).map(\.code)
        }
        XCTAssertEqual(intents("嗯 你也是"), ["COLD_BRIEF"], "语气词开头 + 少量残留应判敷衍")
        XCTAssertEqual(intents("嗯嗯 好"), ["COLD_BRIEF"])
        XCTAssertEqual(intents("在"), ["COLD_BRIEF"])
        // 下面三条验的是「不误伤冷淡」：命中 CHECK_IN / EMOTIONAL / NEUTRAL_TALK 都是对的
        //（「在干嘛」本来就是她在查你在不在），错的是把它判成 COLD_BRIEF。
        XCTAssertFalse(intents("在干嘛").contains("COLD_BRIEF"), "以「在」开头但她在问我，不能判成冷淡")
        XCTAssertFalse(intents("嗯，我今天加班到十点才回家").contains("COLD_BRIEF"), "残留超 4 字不判敷衍")
        XCTAssertFalse(intents("是啊，不过总算忙完了").contains("COLD_BRIEF"), "不能因为含「啊」就判冷淡")
    }

    /// 同一输入必须给出同一结果（词典序无关、无 Dictionary 迭代顺序泄漏）
    func testDeterminism() throws {
        let f = try fixtures()
        for c in f.cases.prefix(30) {
            let a = engine.analyze(raw: c.raw, hour: c.hour, plannedAction: c.action)
            let b = engine.analyze(raw: c.raw, hour: c.hour, plannedAction: c.action)
            XCTAssertEqual(a?.score.raw, b?.score.raw, "\(c.id) 两次结果不同")
            XCTAssertEqual(a?.intents.map(\.code), b?.intents.map(\.code), "\(c.id) 意图不稳定")
        }
    }
}
