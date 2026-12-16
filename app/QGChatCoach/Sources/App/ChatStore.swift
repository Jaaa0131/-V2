import Foundation
import SwiftUI
import Combine
#if canImport(UIKit)
import UIKit
#endif

/// 对话页的状态：一个女生、一屏消息、一次生成。
///
/// 规则链与生成链沿用 AppState 里那条（规则 → 检索 → 模型 → 兜底），这里只负责
/// 把「贴一句」变成「她的最后一条消息 + 三条候选」，并把候选落进 ProfileStore。
/// 别在这里另写一套打分 —— 两套口径一定有一天会打起来。
@MainActor
final class ChatStore: ObservableObject {
    let profiles = ProfileStore.shared
    let models = ModelManager()

    @Published var currentGirlID: UUID?
    @Published var panelOpen = false
    @Published var analysisFor: ChatMessage?
    @Published var generating = false
    @Published var draft = ""
    @Published var toast: String?

    private(set) var kb: KnowledgeBase?
    private var retriever: CaseRetriever?
    private lazy var pairIndex = ReplyPairSearch.loadBundled()
    private lazy var classify = ClassifyCatalog.load()
    private var bag = Set<AnyCancellable>()

    init() {
        kb = KnowledgeBase.load()
        if let kb { retriever = CaseRetriever(index: kb.index) }
        models.objectWillChange
            .sink { [weak self] _ in self?.objectWillChange.send() }
            .store(in: &bag)
        profiles.objectWillChange
            .sink { [weak self] _ in self?.objectWillChange.send() }
            .store(in: &bag)
        models.refresh()
        seedIfEmpty()
        QLog.step("chat kb=\(kb == nil ? "缺失" : "已加载") girls=\(profiles.girls.count) 模型=\(models.installed.count)")
    }

    // MARK: - 女生

    var currentGirl: GirlProfile? {
        guard let id = currentGirlID else { return profiles.sortedGirls().first }
        return profiles.girl(id: id)
    }

    func select(_ id: UUID) {
        currentGirlID = id
        profiles.markRead(id)
    }

    func addGirl(name: String) -> UUID {
        let g = profiles.addGirl(GirlProfile(name: name))
        currentGirlID = g.id
        return g.id
    }

    /// 首次启动给一个空壳，免得进来是一片白
    private func seedIfEmpty() {
        if profiles.girls.isEmpty {
            _ = profiles.addGirl(GirlProfile(name: "阿缱"))
        }
        if currentGirlID == nil { currentGirlID = profiles.sortedGirls().first?.id }
    }

    func setType8(_ t: GirlType) {
        guard var g = currentGirl else { return }
        g.type8 = t
        profiles.update(g)
        objectWillChange.send()
    }

    func setBaseline(_ b: SheBaseline) {
        guard var g = currentGirl else { return }
        g.baseline = b
        profiles.update(g)
        objectWillChange.send()
    }

    func saveGirl(_ g: GirlProfile) {
        profiles.update(g)
        objectWillChange.send()
    }

    func messages() -> [ChatMessage] {
        guard let id = currentGirlID else { return [] }
        return profiles.messages(for: id)
    }

    func candidates(for message: ChatMessage) -> [ReplyCandidate] {
        profiles.candidates(for: message.id)
    }

    // MARK: - 收发

    /// 她发来一条：落库，然后跑一次生成
    func receiveHerText(_ text: String) async {
        let body = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !body.isEmpty, let girlID = currentGirlID else { return }
        let msg = profiles.appendMessage(ChatMessage(girlID: girlID, side: .her, kind: .text, text: body,
                                                     sentAt: Date(), importJobID: nil, orderKey: 0))
        await generateCandidates(for: msg)
    }

    /// 我发出去一条（候选复制后也走这里）
    func sendMine(_ text: String) {
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              let girlID = currentGirlID else { return }
        _ = profiles.appendMessage(ChatMessage(girlID: girlID, side: .me, kind: .text, text: text,
                                               sentAt: Date(), importJobID: nil, orderKey: 0))
        draft = ""
        panelOpen = false
    }

    /// 点候选的复制键：落一条「我」的消息，并提示已复制
    func useCandidate(_ cand: ReplyCandidate, for message: ChatMessage) {
        sendMine(cand.text)
        UIPasteboardShim.copy(cand.text)
        toast = "已复制，去微信粘贴发出"
    }

    func editCandidate(_ cand: ReplyCandidate, to text: String, for message: ChatMessage) {
        var c = cand
        c.text = text
        profiles.updateCandidate(c, for: message.id)
    }

    // MARK: - 生成

    func generateCandidates(for message: ChatMessage?) async {
        guard let kb, let message, let girlID = currentGirlID else { return }
        if models.current.isMock { _ = await models.reloadIfNeeded() }
        guard !models.current.isMock else {
            toast = "模型还没加载：设置 → 本地模型 点「加载」"
            return
        }
        generating = true
        defer { generating = false }

        let history = profiles.messages(for: girlID)
        let raw = history.suffix(20).map { ($0.side == .me ? "我：" : "她：") + $0.text }.joined(separator: "\n")
        let engine = CoachEngine(kb: kb)
        guard var rep = engine.analyze(raw: raw, hour: Calendar.current.component(.hour, from: Date()),
                                       plannedAction: "") else {
            toast = "没解析出她的消息"
            return
        }
        let snippets = retriever?.retrieve(rep.lastHer) ?? []
        let config = models.longContextMode ? GenerationConfig.profileB : .profileA
        let record = history.suffix(20).map { ($0.side == .me ? "我：" : "她：") + $0.text }
        let index = pairIndex
        let engineImpl = models.current

        // 云端模型：走自然口语提示词，不套本地 3B 那套硬判定与重写。
        if models.isRemoteActive {
            let prompt = PromptAssembler.cloudPrompt(her: rep.lastHer, record: record, report: rep)
            do {
                let raw = try await engineImpl.generate(prompt: prompt, maxTokens: 320,
                                                        temperature: 0.7, onToken: nil)
                let norm = ReplyMetrics.normKeys(ReplyMetrics.extractObject(raw) ?? [:])
                let replies = ["steady", "push", "pull_back"].compactMap { k -> String? in
                    guard let s = norm[k] as? String else { return nil }
                    let t = s.trimmingCharacters(in: .whitespacesAndNewlines)
                    return t.isEmpty ? nil : t
                }
                guard replies.count == 3 else {
                    toast = "云端返回缺档：\(raw.prefix(50))"
                    return
                }
                finish(replies, to: rep, girlID: girlID, message: message, engineName: engineImpl.name)
                return
            } catch {
                QLog.step("remote 失败：\(error.localizedDescription)")
                toast = "云端失败：\(error.localizedDescription)"
                return
            }
        }

        let draftResult = await GenerationPipeline.generate(
            her: rep.lastHer, record: record, report: rep, snippets: snippets,
            config: config, index: index,
            send: { prompt, maxTokens, temperature in
                try await engineImpl.generate(prompt: prompt, maxTokens: maxTokens,
                                              temperature: temperature, onToken: nil)
            })

        finish(draftResult.replies, to: rep, girlID: girlID, message: message,
               engineName: engineImpl.name)
        if !draftResult.repairs.isEmpty {
            toast = draftResult.repairs.joined(separator: "；")
        }
    }

    /// 生成完的收尾：回写档案、建三条候选、挂表情包。
    private func finish(_ replies: [String], to rep: CoachReport, girlID: String,
                        message: ChatMessage, engineName: String) {
        var rep = rep
        rep.lines = replies
        rep.engineName = engineName
        lastReport = rep

        // 分类与阶段回写到档案：这两个是规则算的，不是手填
        if var g = profiles.girl(id: girlID) {
            g.stageID = rep.stage.id
            g.score = rep.score.raw
            if g.type8 == nil { g.type8 = inferType(from: rep, girl: g) }
            profiles.update(g)
        }

        let tones = ["稳", "进", "退"]
        var list: [ReplyCandidate] = []
        for (i, line) in replies.prefix(3).enumerated() {
            var cand = ReplyCandidate(tone: tones[min(i, 2)], text: line)
            if profiles.settings.allowStickerPick,
               let s = plausibleSticker(stage: rep.stage.id, emotion: rep.intents.first?.code) {
                cand.stickerID = s.id
            }
            list.append(cand)
        }
        profiles.setCandidates(list, for: message.id)
    }

    /// 表情包只在「情绪明确、阶段对得上」时才挂上去；拿不准就不挂，比挂错强
    private func plausibleSticker(stage: String, emotion: String?) -> Sticker? {
        let pool = profiles.pickableStickers(stage: stage, emotion: emotion)
        return pool.first { $0.stages.isEmpty || $0.stages.contains(stage) }
    }

    /// 八类推断：先看性爱线（快慢），再看时间线（给不给确定），最后看身份线。
    /// 只当作默认值，用户可以手改，改了就永不被覆盖。
    private func inferType(from rep: CoachReport, girl: GirlProfile) -> GirlType? {
        guard let intents = rep.intents.first else { return nil }
        let code = intents.code.lowercased()
        let sex: AxisSex = code.contains("emotion") || code.contains("test") ? .denier : .justifier
        let time: AxisTime = rep.score.raw >= 5 ? .investor : .tester
        let identity: AxisIdentity = rep.score.raw >= 7 ? .idealist : .realist
        _ = (sex, time, identity)
        switch (time, sex, identity) {
        case (.tester, .denier, .idealist): return .player
        case (.tester, .justifier, .idealist): return .socialite
        case (.investor, .denier, .idealist): return .romantic
        case (.investor, .justifier, .idealist): return .cinderella
        case (.tester, .denier, .realist): return .privateDancer
        case (.tester, .justifier, .realist): return .fox
        case (.investor, .denier, .realist): return .connoisseur
        case (.investor, .justifier, .realist): return .modern
        }
    }

    func analysis(for message: ChatMessage) -> CoachReport? {
        // 抽屉与资料页共用最近一次报告；报告只对「她最后一句」成立
        lastReport
    }

    /// 最近一次生成的完整报告（抽屉与资料页共用）
    @Published var lastReport: CoachReport?

    func remember(_ rep: CoachReport) { lastReport = rep }

    // MARK: - 发现页用的两件工具

    /// 只跑规则，不写盘
    func analyze(_ raw: String) -> CoachReport? {
        guard let kb else { return nil }
        return CoachEngine(kb: kb).analyze(raw: raw,
                                           hour: Calendar.current.component(.hour, from: Date()))
    }

    /// 给定报告，只做「三条回复」这一步（发现页复用同一条生成链）
    func draftThree(her: String, report: CoachReport) async -> [String] {
        if models.current.isMock { _ = await models.reloadIfNeeded() }
        guard !models.current.isMock else {
            toast = "模型还没加载：设置 → 本地模型 点「加载」"
            return []
        }
        let snippets = retriever?.retrieve(her) ?? []
        let config = models.longContextMode ? GenerationConfig.profileB : .profileA
        let index = pairIndex
        let engineImpl = models.current
        let draft = await GenerationPipeline.generate(
            her: her, record: ["她：" + her], report: report, snippets: snippets,
            config: config, index: index,
            send: { prompt, maxTokens, temperature in
                try await engineImpl.generate(prompt: prompt, maxTokens: maxTokens,
                                              temperature: temperature, onToken: nil)
            })
        var rep = report
        rep.lines = draft.replies
        rep.engineName = engineImpl.name
        lastReport = rep
        return Array(draft.replies.prefix(3))
    }

    /// 朋友圈内容 → 情绪 / 可聊点 / 别碰 / 建议。
    /// 有模型就由模型读（比关键词表准一截），模型没加载或输出不可用就落回规则版。
    func analyzeMoments(_ text: String) async -> MomentsAnalysis {
        let anchorResult = AnchorExtractor.anchors(text, k: 6, index: pairIndex)
        let rule = MomentsAnalyzer.analyze(text, anchors: anchorResult.words)
        if models.current.isMock {
            _ = await models.reloadIfNeeded()
        }
        let engine = models.current
        guard !engine.isMock else { return rule }
        do {
            let raw = try await engine.generate(prompt: PromptText.momentsPrompt(text),
                                                maxTokens: 180, temperature: 0.3, onToken: nil)
            if let obj = ReplyMetrics.extractObject(raw),
               let merged = MomentsAnalyzer.merge(model: obj, into: rule) {
                return merged
            }
        } catch {
            // 模型这一步失败不回退整条链路，规则版照样给出结果
        }
        return rule
    }

    var catalog: ClassifyCatalog? { classify }
}

/// UIPasteboard 的薄封装：让 ChatStore 不直接 import UIKit
enum UIPasteboardShim {
    static func copy(_ text: String) {
        #if canImport(UIKit)
        UIPasteboard.general.string = text
        #endif
    }
}
// ci-trigger 2026-12-13: v1.3 首编验证
// [rebuild-llama] 缓存里没有 xcframework，重编一次并写回缓存
