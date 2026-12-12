import Foundation
import SwiftUI

/// 应用状态：知识库、规则引擎、模型管理器、当前报告、历史。
///
/// 一次生成只走一条链：规则（确定性）→ 检索（确定性）→ 生成链（可变）→ 兜底（确定性）。
/// 模型挂了、模型跑飞了、模型少给一档，整条链都还能给出三条能发的回复 —— 这是 v10 的成绩来源，
/// 不是「调高温度重试」能替代的。
@MainActor
final class AppState: ObservableObject {
    @Published var rawInput = ""
    @Published var report: CoachReport?
    @Published var snippets: [Snippet] = []
    @Published var isGenerating = false
    @Published var statusText = ""
    @Published var errorText: String?
    @Published var history: [CoachReport] = []
    @Published var plannedAction = ""

    let models = ModelManager()
    private(set) var kb: KnowledgeBase?
    private var retriever: CaseRetriever?
    /// 回复对检索索引：244 对，100 KB 级，一次读进内存
    private lazy var pairIndex = ReplyPairSearch.loadBundled()

    init() {
        kb = KnowledgeBase.load()
        if let kb {
            retriever = CaseRetriever(index: kb.index)
        }
        models.refresh()
    }

    var kbReady: Bool { kb != nil }

    /// 记录窗口：以她最后一句为锚的最近 20 轮，喂给模型与校验
    func recordLines(_ turns: [Turn]) -> [String] {
        turns.suffix(20).map { ($0.side == "me" ? "我：" : "她：") + $0.text }
    }

    func analyzeOnly() {
        guard let kb else { errorText = "知识库资源缺失"; return }
        let engine = CoachEngine(kb: kb)
        guard let rep = engine.analyze(raw: rawInput, hour: hourOfNow(), plannedAction: plannedAction) else {
            errorText = "没解析出她的消息（每行一条，或用「我: / 她: 」前缀）"
            return
        }
        errorText = nil
        report = rep
        snippets = retriever?.retrieve(rep.lastHer) ?? []
    }

    func generate() async {
        guard kb != nil else { errorText = "知识库资源缺失"; return }
        analyzeOnly()
        guard var rep = report else { return }
        isGenerating = true
        defer { isGenerating = false }

        let turns = ChatParser.parse(rawInput)
        let record = recordLines(turns)
        let config = models.longContextMode ? GenerationConfig.profileB : .profileA
        let engine = models.current
        let index = pairIndex

        let draft = await GenerationPipeline.generate(
            her: rep.lastHer,
            record: record,
            report: rep,
            snippets: snippets,
            config: config,
            index: index,
            send: { prompt, maxTokens, temperature in
                try await engine.generate(prompt: prompt, maxTokens: maxTokens,
                                          temperature: temperature, onToken: nil)
            })

        rep.lines = draft.replies
        rep.engineName = engine.name
        statusText = draft.repairs.isEmpty ? "" : draft.repairs.joined(separator: "；")
        report = rep
        history.insert(rep, at: 0)
    }

    private func hourOfNow() -> Int {
        Calendar.current.component(.hour, from: Date())
    }
}
