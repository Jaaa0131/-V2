import XCTest
@testable import QGChatCoach

/// 提示词预算与输出校验。
///
/// 这两块是「模型能干什么」的物理边界：预算溢出一个 token，模型就被截断成半个 JSON；
/// 校验放过一个人名，用户就照着编出来的「她闺蜜小雅」去聊天。
final class PromptBudgetTests: XCTestCase {

    private var engine: CoachEngine!

    override func setUpWithError() throws {
        let kb = try XCTUnwrap(KnowledgeBase.load())
        engine = CoachEngine(kb: kb)
    }

    private func makeReport(_ raw: String = "她：今天加班到十点，累死了，你呢") throws -> CoachReport {
        try XCTUnwrap(engine.analyze(raw: raw))
    }

    private var capA: Int {
        let b = PromptAssembler.Budget.profileA
        return b.system + b.method + b.cases + b.failures + b.record + b.fewShot + b.output + b.overhead
    }

    // MARK: - 预算

    func testNormalPromptFitsBudget() throws {
        let rep = try makeReport()
        let record = ["我：在干嘛", rep.lastHer]
        let prompt = PromptAssembler.build(report: rep, record: record, snippets: [])
        XCTAssertLessThanOrEqual(PromptAssembler.approxTokens(prompt), capA,
                                 "常规输入就超预算，预算表配错了")
    }

    func testLongRecordStillFitsBudget() throws {
        let rep = try makeReport()
        // 200 轮灌水，每轮 60 字 —— 真实场景里用户会粘贴整段聊天
        let record = (0..<200).map { i in
            i % 2 == 0
            ? "我：" + String(repeating: "今天工作有点琐碎", count: 6) + "\(i)"
            : "她：" + String(repeating: "嗯还行吧", count: 11) + "\(i)"
        } + ["她：" + rep.lastHer]
        let prompt = PromptAssembler.build(report: rep, record: record, snippets: [])
        XCTAssertLessThanOrEqual(PromptAssembler.approxTokens(prompt), capA,
                                 "长记录没被削到预算内")
        XCTAssertTrue(prompt.contains("<record>"), "削得太狠，把 record 整段砍了")
    }

    func testRecordKeepsTail() throws {
        let record = (0..<30).map { "我：第\($0)句" } + ["她：最后一句必须在"]
        let trimmed = PromptAssembler.trimRecord(record, budget: 180)
        XCTAssertTrue(trimmed.contains("最后一句必须在"), "窗口削掉了最新一轮 —— 那是唯一有信息量的一轮")
        XCTAssertFalse(trimmed.contains("第0句"), "最早几轮该被削掉")
    }

    func testEmptySnippetsOmitCaseBlock() throws {
        let rep = try makeReport()
        let prompt = PromptAssembler.build(report: rep, record: ["她：嗯"], snippets: [])
        XCTAssertFalse(prompt.contains("<tone_ref>"), "没有片段却留了空语气参考块，白烧 token")
        XCTAssertTrue(prompt.contains("<method>"), "方法层被削掉了 —— 模型就只剩编")
        XCTAssertEqual(prompt.contains("<watch>"), !rep.failures.isEmpty,
                       "失误块与 failures 不一致")
    }

    /// 方法层是生成的主依据，四类信息缺一不可；缺了模型只能编通用好听话。
    func testMethodBlockCarriesStrategy() throws {
        let rep = try makeReport("她：你是不是对每个女生都这么会聊")
        let prompt = PromptAssembler.build(report: rep, record: ["她：你是不是对每个女生都这么会聊"], snippets: [])
        XCTAssertTrue(prompt.contains("她这句在做什么"), "缺 her_state，模型不知道这句在干嘛")
        XCTAssertTrue(prompt.contains("她想要"), "缺 wants，模型会答她嘴上问的")
        XCTAssertTrue(prompt.contains("怎么接"), "缺 strategy，模型只能编")
        XCTAssertTrue(prompt.contains("别做"), "缺 avoid，模型会往坑里走")
        XCTAssertTrue(prompt.contains("推进条件"), "缺推进条件，模型会提前约")
    }

    /// 语气参考只留一条，且明确标注不可照抄 —— 这是「方法生成」与「台词汇编」的分界。
    func testCaseBlockIsToneRefOnly() throws {
        let rep = try makeReport()
        let snips = (0..<5).map {
            Snippet(caseID: "c\($0)", source: "syn", text: "片段\($0)", score: 1.0 - Double($0) * 0.1)
        }
        let prompt = PromptAssembler.build(report: rep, record: ["她：嗯"], snippets: snips)
        XCTAssertTrue(prompt.contains("<tone_ref>"))
        XCTAssertTrue(prompt.contains("别照抄"), "语气参考没标注不可照抄，模型会直接搬句子")
        XCTAssertTrue(prompt.contains("片段0"))
        XCTAssertFalse(prompt.contains("片段3"), "语气参考塞了多条，挤掉方法层与记录")
    }

    /// 默认不喂 few-shot：喂配对等于暗示「照着仿」，与「自己给答案」相冲。
    func testFewShotDisabledByDefault() throws {
        let rep = try makeReport()
        let shots = [("她：在吗", "我：在"), ("她：忙吗", "我：不忙")]
        let prompt = PromptAssembler.build(report: rep, record: ["她：嗯"], snippets: [], fewShot: shots)
        XCTAssertFalse(prompt.contains("我：在"), "默认预算下 few-shot 不该进提示词")
    }

    func testProfileBFitsWhenEnabled() throws {
        let rep = try makeReport()
        let b = PromptAssembler.Budget.profileB
        let capB = b.system + b.method + b.cases + b.failures + b.record + b.fewShot + b.output + b.overhead
        let record = (0..<80).map { "她：" + String(repeating: "今天真的有点累", count: 4) + "\($0)" }
        let prompt = PromptAssembler.build(report: rep, record: record, snippets: [], budget: b)
        XCTAssertLessThanOrEqual(PromptAssembler.approxTokens(prompt), capB)
    }

    func testOutputReserveNeverTrimmed() throws {
        let rep = try makeReport()
        let record = (0..<300).map { _ in "她：" + String(repeating: "嗯", count: 80) }
        let prompt = PromptAssembler.build(report: rep, record: record, snippets: [])
        XCTAssertTrue(prompt.contains("<out>"), "输出段被削掉了 —— 模型会不知道要出 JSON")
    }

    // MARK: - 输出校验

    private func goodJSON(_ a: String = "先歇会儿，别硬撑", _ b: String = "那明天我请你吃饭补回来",
                          _ c: String = "早点睡") -> String {
        """
        {"replies":[{"tone":"稳","text":"\(a)"},{"tone":"进","text":"\(b)"},{"tone":"退","text":"\(c)"}],"note":"她在自述疲惫"}
        """
    }

    func testValidatorAcceptsWellFormed() {
        let allowed = OutputValidator.allowedEntities(record: ["她：今天加班到十点，累死了"], kbLines: [])
        let r = OutputValidator.parse(goodJSON(), allowed: allowed)
        XCTAssertNotNil(r)
        XCTAssertEqual(r?.reply.replies.count, 3)
        XCTAssertFalse(r?.repaired ?? true)
    }

    func testValidatorRejectsTooFewReplies() {
        let raw = #"{"replies":[{"text":"嗯"}],"note":"x"}"#
        XCTAssertNil(OutputValidator.parse(raw, allowed: []), "只有一条也算通过，用户就没得选")
    }

    func testValidatorHandlesFence() {
        let raw = "好的，这是回复：\n```json\n" + goodJSON() + "\n```\n希望有用"
        let r = OutputValidator.parse(raw, allowed: [])
        XCTAssertNotNil(r, "带围栏的输出没被解出来 —— 本地小模型最爱加围栏")
        XCTAssertEqual(r?.reply.replies.count, 3)
    }

    func testValidatorStripsHallucinatedName() {
        // 白名单取自真实输入 + KB 台词，这里用三条正常回复充当「KB 台词」，
        // 只给「林小雨」留一个孤立未知片段。
        let base = ["先歇会儿，别硬撑", "那明天我请你吃饭补回来", "早点睡"]
        let allowed = OutputValidator.allowedEntities(
            record: ["她：今天加班到十点，累死了"], kbLines: base)
        let raw = goodJSON("林小雨说" + base[0], base[1], base[2])
        let r = OutputValidator.parse(raw, allowed: allowed)
        XCTAssertNotNil(r)
        XCTAssertTrue(r?.repaired ?? false, "编造的人名没被拦")
        XCTAssertFalse(r!.reply.replies.contains { $0.contains("林小雨") })
        XCTAssertEqual(r!.reply.replies.first, base[0], "剔除人名时把整句也削了")
    }

    func testAllowedEntitiesCoverRecordBigrams() {
        let allowed = OutputValidator.allowedEntities(record: ["她：我在三里屯上班"], kbLines: [])
        XCTAssertTrue(allowed.contains("三里"), "记录里的专有名词应当进白名单")
        XCTAssertTrue(allowed.contains("屯上"))
    }

    func testValidatorFallsBackOnGarbage() {
        XCTAssertNil(OutputValidator.parse("我觉得你应该主动一点", allowed: []))
        XCTAssertNil(OutputValidator.parse("", allowed: []))
    }
}
