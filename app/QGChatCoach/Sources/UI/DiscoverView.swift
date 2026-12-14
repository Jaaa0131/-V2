import SwiftUI
import PhotosUI

/// 发现页：不在聊天里也能问的三件事 —— 破冰开场、朋友圈分析、知识问答。
/// 破冰出三条可复制的开场；朋友圈出「情绪 / 可聊点 / 别碰 / 建议」的分析卡（不是接话）。
struct DiscoverView: View {
    @EnvironmentObject private var store: ChatStore
    @State private var mode: Mode = .icebreak
    @State private var input = ""
    @State private var log: [Entry] = []
    @State private var busy = false
    @State private var expanded: UUID?
    @State private var pickerItems: [PhotosPickerItem] = []

    enum Mode: String, CaseIterable, Identifiable {
        case icebreak = "破冰开场"
        case moments = "朋友圈分析"
        case ask = "知识问答"
        var id: String { rawValue }
        var icon: String {
            switch self {
            case .icebreak: return "sparkles"
            case .moments: return "photo.on.rectangle"
            case .ask: return "questionmark.bubble"
            }
        }
        var hint: String {
            switch self {
            case .icebreak: return "把她的朋友圈截图或文字发我，我给三条开场，并说明为什么这么开。"
            case .moments: return "贴她的朋友圈截图或文字，我读情绪、可聊点、别碰什么。"
            case .ask: return "问课程里的概念、某句话怎么回、某个阶段怎么推。"
            }
        }
    }

    struct Entry: Identifiable {
        let id = UUID()
        let side: MessageSide
        let text: String
        /// 截图原图 —— 气泡里显示这张图本身，OCR 文字只拿来分析
        var image: UIImage? = nil
        var lines: [String] = []
        var note: String = ""
        var analysis: MomentsAnalysis? = nil
    }

    var body: some View {
        VStack(spacing: 0) {
            modeBar
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 10) {
                        if log.isEmpty {
                            Text(mode.hint)
                                .font(.system(size: 13))
                                .foregroundStyle(Theme.sub)
                                .padding(12)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .background(Theme.cell, in: RoundedRectangle(cornerRadius: 10))
                        }
                        ForEach(log) { e in
                            entryView(e).id(e.id)
                        }
                        if busy {
                            HStack(spacing: 8) {
                                ProgressView().controlSize(.small)
                                Text(mode == .moments ? "正在读…" : "正在写…")
                                    .font(.system(size: 13)).foregroundStyle(Theme.sub)
                            }
                        }
                    }
                    .padding(12)
                }
                .scrollDismissesKeyboard(.interactively)
                .onChange(of: log.count) { _, _ in
                    if let last = log.last { withAnimation { proxy.scrollTo(last.id, anchor: .bottom) } }
                }
            }
            inputBar
        }
        .background(Theme.bg)
        .navigationTitle("发现")
        .onChange(of: pickerItems) { _, items in
            guard let item = items.first else { return }
            Task {
                if let data = try? await item.loadTransferable(type: Data.self),
                   let img = UIImage(data: data) {
                    try? await loadImageText(img)
                }
                pickerItems = []
            }
        }
    }

    private var modeBar: some View {
        HStack(spacing: 8) {
            ForEach(Mode.allCases) { m in
                Button { mode = m } label: {
                    VStack(spacing: 6) {
                        Image(systemName: m.icon)
                            .font(.system(size: 20, weight: .light))
                            .foregroundStyle(mode == m ? Theme.green : Theme.sub)
                        Text(m.rawValue).font(.system(size: 12))
                            .foregroundStyle(mode == m ? Theme.text : Theme.sub)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 12)
                    .background(Theme.cell, in: RoundedRectangle(cornerRadius: 10))
                    .overlay(RoundedRectangle(cornerRadius: 10)
                        .stroke(mode == m ? Theme.green.opacity(0.4) : .clear))
                }
                .buttonStyle(.plain)
            }
        }
        .padding(.horizontal, 12).padding(.top, 8)
    }

    private var inputBar: some View {
        HStack(spacing: 10) {
            PhotosPicker(selection: $pickerItems, maxSelectionCount: 1, matching: .images) {
                Image(systemName: "photo.on.rectangle")
                    .font(.system(size: 22, weight: .light)).foregroundStyle(Theme.text)
            }
            TextField(mode == .ask ? "问点什么…" : "贴她刚发的 / 朋友圈…", text: $input, axis: .vertical)
                .lineLimit(1...4)
                .font(.system(size: 15))
                .padding(.horizontal, 10).padding(.vertical, 8)
                .background(Theme.cell, in: RoundedRectangle(cornerRadius: 8))
            Button {
                Task { await send() }
            } label: {
                Text("发送")
                    .font(.system(size: 14, weight: .medium))
                    .foregroundStyle(.white)
                    .padding(.horizontal, 14).padding(.vertical, 8)
                    .background(Theme.green, in: RoundedRectangle(cornerRadius: 6))
            }
            .disabled(busy)
        }
        .padding(.horizontal, 12).padding(.vertical, 8)
        .background(Theme.cell.opacity(0.96))
        .overlay(alignment: .top) { Rectangle().fill(Theme.line).frame(height: 0.5) }
    }

    @ViewBuilder
    private func entryView(_ e: Entry) -> some View {
        HStack(alignment: .top, spacing: 8) {
            if e.side == .me { Spacer(minLength: 30) }
            if e.side == .her {
                Text("AI").font(.system(size: 12, weight: .semibold)).foregroundStyle(.white)
                    .frame(width: 28, height: 28)
                    .background(Theme.green, in: RoundedRectangle(cornerRadius: 5))
            }
            VStack(alignment: .leading, spacing: 8) {
                if let img = e.image {
                    Image(uiImage: img)
                        .resizable()
                        .scaledToFit()
                        .frame(maxWidth: 170, maxHeight: 260)
                        .clipShape(RoundedRectangle(cornerRadius: 8))
                        .overlay(RoundedRectangle(cornerRadius: 8).stroke(Theme.line, lineWidth: 0.5))
                } else {
                    Text(e.text)
                        .font(.system(size: 15))
                        .foregroundStyle(e.side == .me ? .white : Theme.text)
                        .padding(.horizontal, 10).padding(.vertical, 8)
                        .background(e.side == .me ? Theme.bubbleMe : Theme.cell,
                                    in: RoundedRectangle(cornerRadius: 8))
                }

                if let a = e.analysis {
                    analysisCard(a)
                }

                if !e.lines.isEmpty {
                    linesCard(e)
                }
            }
            if e.side == .me {
                Text("我").font(.system(size: 12, weight: .semibold)).foregroundStyle(.white)
                    .frame(width: 28, height: 28)
                    .background(Theme.avatarColor("我"), in: RoundedRectangle(cornerRadius: 5))
            }
            if e.side == .her { Spacer(minLength: 30) }
        }
    }

    private func analysisCard(_ a: MomentsAnalysis) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            analysisRow("情绪", a.mood)
            if !a.topics.isEmpty {
                VStack(alignment: .leading, spacing: 5) {
                    Text("可聊点（点⧉复制）").font(.system(size: 11.5)).foregroundStyle(Theme.faint)
                    ForEach(Array(a.topics.enumerated()), id: \.offset) { _, t in
                        HStack(alignment: .top, spacing: 8) {
                            Text("•").foregroundStyle(Theme.sub)
                            Text(t).font(.system(size: 13.5)).frame(maxWidth: .infinity, alignment: .leading)
                            Button {
                                UIPasteboardShim.copy(t)
                                store.toast = "已复制"
                            } label: {
                                Image(systemName: "doc.on.doc")
                                    .font(.system(size: 12)).foregroundStyle(Theme.green)
                                    .padding(4)
                                    .background(Theme.green.opacity(0.10), in: RoundedRectangle(cornerRadius: 5))
                            }
                        }
                    }
                }
            }
            if !a.avoid.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    Text("别碰").font(.system(size: 11.5)).foregroundStyle(Theme.faint)
                    ForEach(Array(a.avoid.enumerated()), id: \.offset) { _, t in
                        Text("· \(t)").font(.system(size: 13)).foregroundStyle(Theme.sub)
                    }
                }
            }
            if !a.keywords.isEmpty {
                Text("她提到的词：\(a.keywords.joined(separator: " / "))")
                    .font(.system(size: 11.5)).foregroundStyle(Theme.faint)
            }
            Text(a.advice).font(.system(size: 12)).foregroundStyle(Theme.sub)
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 8))
        .overlay(RoundedRectangle(cornerRadius: 8).stroke(Theme.line, lineWidth: 0.5))
    }

    private func analysisRow(_ k: String, _ v: String) -> some View {
        HStack(alignment: .top, spacing: 8) {
            Text(k).font(.system(size: 11.5)).foregroundStyle(Theme.faint).frame(width: 48, alignment: .leading)
            Text(v).font(.system(size: 13.5)).foregroundStyle(Theme.text)
        }
    }

    private func linesCard(_ e: Entry) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("三条 · 点⧉复制发出 · 右下角看分析")
                .font(.system(size: 11)).foregroundStyle(Theme.faint)
                .padding(.horizontal, 10).padding(.top, 8).padding(.bottom, 4)
            ForEach(Array(e.lines.enumerated()), id: \.offset) { i, line in
                HStack(spacing: 8) {
                    ToneBadge(tone: ["稳", "进", "退"][min(i, 2)])
                    Text(line).font(.system(size: 15)).frame(maxWidth: .infinity, alignment: .leading)
                    Button {
                        UIPasteboardShim.copy(line)
                        store.toast = "已复制"
                    } label: {
                        Image(systemName: "doc.on.doc")
                            .font(.system(size: 13)).foregroundStyle(Theme.green)
                            .padding(5)
                            .background(Theme.green.opacity(0.10), in: RoundedRectangle(cornerRadius: 5))
                    }
                }
                .padding(.horizontal, 10).padding(.vertical, 7)
            }
            if !e.note.isEmpty {
                Text(e.note).font(.system(size: 11.5)).foregroundStyle(Theme.faint)
                    .padding(.horizontal, 10).padding(.bottom, 8)
            }
            Button {
                expanded = expanded == e.id ? nil : e.id
            } label: {
                HStack(spacing: 4) {
                    Text(expanded == e.id ? "收起分析" : "展开分析")
                    Image(systemName: expanded == e.id ? "chevron.down" : "chevron.up")
                }
                .font(.system(size: 12)).foregroundStyle(Theme.sub)
                .frame(maxWidth: .infinity, alignment: .trailing)
                .padding(.horizontal, 10).padding(.vertical, 8)
            }
        }
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 8))
        .overlay(RoundedRectangle(cornerRadius: 8).stroke(Theme.line, lineWidth: 0.5))
    }

    private func loadImageText(_ img: UIImage) async throws {
        let lines = try await ScreenshotOCR.lines(in: img)
        let text = lines.map(\.text).joined(separator: " ")
        await submit(text: text, image: img)
    }

    private func send() async {
        let text = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }
        input = ""
        await submit(text: text, image: nil)
    }

    /// 文字与截图走同一条路：气泡里是原图（有图时），分析用的是 OCR 文字。
    private func submit(text: String, image: UIImage?) async {
        guard !busy else { return }
        log.append(Entry(side: .me, text: text, image: image))
        if text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            log.append(Entry(side: .her, text: "这张截图没读出文字，换一张清晰点的再试。"))
            return
        }
        busy = true
        defer { busy = false }

        switch mode {
        case .ask:
            if let answer = askKnowledge(text) {
                log.append(Entry(side: .her, text: answer))
            } else {
                log.append(Entry(side: .her, text: "知识库里没找到这一段，换个说法再问一次。"))
            }
        case .moments:
            let a = await store.analyzeMoments(text)
            log.append(Entry(side: .her, text: "读完了。", analysis: a))
        case .icebreak:
            guard let rep = store.analyze(text) else {
                log.append(Entry(side: .her, text: "这句没落在 20 类里，补一句上下文更像她的话。"))
                return
            }
            let lines = await store.draftThree(her: text, report: rep)
            let note = "读到 \(rep.intents.first?.name ?? "未分类")；\(rep.stateNote)"
            log.append(Entry(side: .her, text: "\(rep.intents.first?.name ?? "未分类") · \(rep.stage.name)",
                             lines: lines, note: note))
        }
    }

    private func askKnowledge(_ q: String) -> String? {
        guard let kb = store.kb else { return nil }
        let hits = IntentMatcher.match(q, rules: kb.intents)
        if let i = hits.first {
            return "\(i.name)：\(i.herState)\n她要的：\(i.wants)\n怎么做：\(i.strategy.prefix(2).joined(separator: "；"))"
        }
        if let st = kb.stages.first(where: { q.contains($0.name) || q.contains($0.id) }) {
            return "\(st.name)：\(st.goal)\n动作：\(st.actions.prefix(2).joined(separator: "；"))\n推进条件：\(st.advanceCondition)"
        }
        return nil
    }
}
