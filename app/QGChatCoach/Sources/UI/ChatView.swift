import SwiftUI
import PhotosUI

/// 对话页：照微信的形态。
/// 三件事必须一眼看到：她说的话、我要发的三条、为什么这么发（右下角展开）。
struct ChatView: View {
    @EnvironmentObject private var store: ChatStore
    @State private var showingImport = false
    @State private var showingStickers = false
    @State private var pickerItems: [PhotosPickerItem] = []
    @FocusState private var focused: Bool

    private var girl: GirlProfile? { store.currentGirl }
    private var draftEmpty: Bool {
        store.draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        VStack(spacing: 0) {
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 10) {
                        if let g = girl, !g.name.isEmpty {
                            Text("今天 \(timeText(Date()))")
                                .font(.system(size: 12))
                                .foregroundStyle(Theme.faint)
                                .frame(maxWidth: .infinity)
                                .padding(.top, 8)
                        }
                        ForEach(store.messages()) { msg in
                            VStack(alignment: .leading, spacing: 8) {
                                MessageRow(msg: msg, girlName: girl?.name ?? "")
                                    .id(msg.id)
                                if msg.side == .her, !store.candidates(for: msg).isEmpty {
                                    CandidateCard(message: msg)
                                }
                            }
                        }
                        if store.generating {
                            HStack(spacing: 8) {
                                ProgressView().controlSize(.small)
                                Text("正在写三条…").font(.system(size: 13)).foregroundStyle(Theme.sub)
                            }
                            .padding(.leading, 46)
                        }
                    }
                    .padding(.horizontal, 12)
                    .padding(.bottom, 12)
                }
                .onChange(of: store.messages().count) { _, _ in
                    if let last = store.messages().last {
                        withAnimation { proxy.scrollTo(last.id, anchor: .bottom) }
                    }
                }
                .scrollDismissesKeyboard(.interactively)
            }
            .background(Theme.bg)

            inputBar

            if store.panelOpen {
                AttachmentPanel(showingImport: $showingImport, showingStickers: $showingStickers,
                                pickerItems: $pickerItems, onClose: { store.panelOpen = false })
                    .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .background(Theme.bg)
        .animation(.easeOut(duration: 0.18), value: store.panelOpen)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .principal) {
                VStack(spacing: 1) {
                    Text(girl?.name ?? "聊天教练").font(.system(size: 17, weight: .semibold))
                    if let g = girl, let t = g.type8 {
                        Text("\(t.displayName) · \(g.baseline?.shortName ?? "?") · \(g.stageID.isEmpty ? "S?" : g.stageID)")
                            .font(.system(size: 11)).foregroundStyle(Theme.faint)
                    }
                }
            }
            ToolbarItem(placement: .topBarTrailing) {
                NavigationLink {
                    ProfileView(girlID: girl?.id)
                } label: {
                    Image(systemName: "person.crop.circle")
                }
            }
            ToolbarItemGroup(placement: .keyboard) {
                Spacer()
                Button("完成") { focused = false }
            }
        }
        .sheet(item: $store.analysisFor) { msg in
            AnalysisSheet(message: msg)
        }
        .sheet(isPresented: $showingImport) {
            ImportView()
        }
        .sheet(isPresented: $showingStickers) {
            StickerLibraryView()
        }
        .onChange(of: pickerItems) { _, items in
            guard !items.isEmpty else { return }
            Task { await loadPicked(items) }
        }
        .overlay(alignment: .top) {
            if let t = store.toast {
                Text(t)
                    .font(.system(size: 13))
                    .padding(.horizontal, 14).padding(.vertical, 8)
                    .background(.ultraThinMaterial, in: Capsule())
                    .padding(.top, 8)
                    .onAppear {
                        DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) {
                            if store.toast == t { store.toast = nil }
                        }
                    }
            }
        }
    }

    // MARK: - 输入栏（在面板上面）

    private var inputBar: some View {
        HStack(alignment: .center, spacing: 10) {
            Button {
                store.toast = "语音还没接，先贴文字"
            } label: {
                Image(systemName: "waveform.circle")
                    .font(.system(size: 27, weight: .light))
                    .foregroundStyle(Theme.text)
            }

            HStack(spacing: 6) {
                TextField("粘贴她刚发的消息…", text: $store.draft, axis: .vertical)
                    .focused($focused)
                    .lineLimit(1...4)
                    .font(.system(size: 15))
                    .submitLabel(.send)
                    .onSubmit { submit() }
                    .onChange(of: store.draft) { _, new in
                        if new.contains("\n") {
                            store.draft = new.replacingOccurrences(of: "\n", with: "")
                            submit()
                        }
                    }
                if draftEmpty {
                    Button {
                        Task { await pasteFromClipboard() }
                    } label: {
                        Image(systemName: "doc.on.clipboard")
                            .font(.system(size: 16))
                            .foregroundStyle(Theme.sub)
                    }
                } else {
                    Button {
                        submit()
                    } label: {
                        Text("发送")
                            .font(.system(size: 14, weight: .semibold))
                            .foregroundStyle(.white)
                            .padding(.horizontal, 12).padding(.vertical, 6)
                            .background(Theme.green, in: RoundedRectangle(cornerRadius: 6))
                    }
                }
            }
            .padding(.horizontal, 10).padding(.vertical, 8)
            .background(Theme.cell, in: RoundedRectangle(cornerRadius: 8))

            Button { store.panelOpen = false; showingStickers = true } label: {
                Image(systemName: "face.smiling")
                    .font(.system(size: 25, weight: .light))
                    .foregroundStyle(Theme.text)
            }

            Button {
                focused = false
                withAnimation { store.panelOpen.toggle() }
            } label: {
                Image(systemName: store.panelOpen ? "xmark.circle" : "plus.circle")
                    .font(.system(size: 26, weight: .light))
                    .foregroundStyle(Theme.text)
            }
        }
        .padding(.horizontal, 12).padding(.vertical, 8)
        .background(Theme.cell.opacity(0.96))
        .overlay(alignment: .top) { Rectangle().fill(Theme.line).frame(height: 0.5) }
    }

    private func submit() {
        let text = store.draft
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        dismissKeyboard()
        store.draft = ""
        Task { await store.receiveHerText(text) }
    }

    private func dismissKeyboard() {
        focused = false
        #if canImport(UIKit)
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder),
                                        to: nil, from: nil, for: nil)
        #endif
    }

    private func pasteFromClipboard() async {
        #if canImport(UIKit)
        if let s = UIPasteboard.general.string, !s.isEmpty {
            store.draft = s
        } else {
            store.toast = "剪贴板是空的"
        }
        #endif
    }

    private func loadPicked(_ items: [PhotosPickerItem]) async {
        guard let girlID = girl?.id else { return }
        var parsed: [ParsedScreenshot] = []
        for (i, item) in items.enumerated() {
            guard let data = try? await item.loadTransferable(type: Data.self),
                  let img = UIImage(data: data) else { continue }
            if let p = try? await ScreenshotImporter.parse(name: "截图\(i + 1)", image: img, girlID: girlID) {
                parsed.append(p)
            }
        }
        pickerItems = []
        guard !parsed.isEmpty else { store.toast = "没认出文字，换张清楚的"; return }
        let ordered = ScreenshotImporter.order(parsed)
        let all = ordered.flatMap(\.messages)
        store.profiles.appendMessages(all)
        store.panelOpen = false
        if let last = all.last(where: { $0.side == .her }) {
            await store.generateCandidates(for: last)
        }
    }

    private func recentHerMessage() -> ChatMessage? {
        store.messages().last { $0.side == .her }
    }

    private func timeText(_ d: Date) -> String {
        let f = DateFormatter()
        f.dateFormat = "HH:mm"
        return f.string(from: d)
    }
}

// MARK: - 单条消息

struct MessageRow: View {
    let msg: ChatMessage
    let girlName: String

    var body: some View {
        HStack(alignment: .top, spacing: 8) {
            if msg.side == .me { Spacer(minLength: 40) }
            if msg.side == .her {
                Avatar(name: girlName)
            }
            Text(msg.text)
                .font(.system(size: 15))
                .foregroundStyle(msg.side == .me ? Color.white : Theme.text)
                .padding(.horizontal, 12).padding(.vertical, 9)
                .background(msg.side == .me ? Theme.bubbleMe : Theme.bubbleHer,
                            in: RoundedRectangle(cornerRadius: Theme.bubbleRadius))
            if msg.side == .her { Spacer(minLength: 40) }
            if msg.side == .me { Avatar(name: "我") }
        }
    }
}

struct Avatar: View {
    let name: String
    var size: CGFloat = 36
    var body: some View {
        RoundedRectangle(cornerRadius: 5)
            .fill(Theme.avatarColor(name))
            .frame(width: size, height: size)
            .overlay(
                Text(String(name.prefix(1)))
                    .font(.system(size: size * 0.45, weight: .semibold))
                    .foregroundStyle(.white)
            )
    }
}

// MARK: - 三条候选

struct CandidateCard: View {
    let message: ChatMessage
    @EnvironmentObject private var store: ChatStore
    @State private var editingID: UUID?
    @State private var buffer = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("三条回复 · 点铅笔改字 · 点⧉复制发出 · 右下角看分析")
                .font(.system(size: 11.5))
                .foregroundStyle(Theme.faint)
                .padding(.horizontal, 12).padding(.top, 10).padding(.bottom, 6)

            ForEach(store.candidates(for: message)) { cand in
                HStack(spacing: 10) {
                    ToneBadge(tone: cand.tone)
                    Text(cand.text)
                        .font(.system(size: 15))
                        .foregroundStyle(Theme.text)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Button {
                        buffer = cand.text
                        editingID = cand.id
                    } label: {
                        Image(systemName: "pencil")
                            .font(.system(size: 14))
                            .foregroundStyle(Theme.faint)
                    }
                    Button {
                        store.useCandidate(cand, for: message)
                    } label: {
                        Image(systemName: "doc.on.doc")
                            .font(.system(size: 14))
                            .foregroundStyle(Theme.green)
                            .padding(6)
                            .background(Theme.green.opacity(0.10), in: RoundedRectangle(cornerRadius: 6))
                    }
                }
                .padding(.horizontal, 12).padding(.vertical, 9)
                Divider().overlay(Theme.line).padding(.leading, 12)
            }

            Button {
                store.analysisFor = message
            } label: {
                HStack(spacing: 4) {
                    Text("展开分析")
                    Image(systemName: "chevron.up")
                }
                .font(.system(size: 12.5))
                .foregroundStyle(Theme.sub)
                .frame(maxWidth: .infinity, alignment: .trailing)
                .padding(.horizontal, 12).padding(.vertical, 9)
            }
        }
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 8))
        .overlay(RoundedRectangle(cornerRadius: 8).stroke(Theme.line, lineWidth: 0.5))
        .padding(.leading, 44)
        .sheet(isPresented: Binding(get: { editingID != nil }, set: { if !$0 { editingID = nil } })) {
            EditCandidateSheet(text: $buffer) { newText in
                if let id = editingID,
                   let cand = store.candidates(for: message).first(where: { $0.id == id }) {
                    store.editCandidate(cand, to: newText, for: message)
                }
                editingID = nil
            }
        }
    }
}

struct ToneBadge: View {
    let tone: String
    var body: some View {
        Text(tone)
            .font(.system(size: 12, weight: .semibold))
            .foregroundStyle(color)
            .frame(width: 22, height: 22)
            .background(color.opacity(0.12), in: RoundedRectangle(cornerRadius: 5))
    }
    private var color: Color {
        switch tone {
        case "进": return Theme.green
        case "退": return Color(red: 0.35, green: 0.45, blue: 0.85)
        default: return Theme.sub
        }
    }
}

struct EditCandidateSheet: View {
    @Binding var text: String
    var onDone: (String) -> Void
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 12) {
                TextEditor(text: $text)
                    .font(.system(size: 16))
                    .padding(8)
                    .background(Theme.cell, in: RoundedRectangle(cornerRadius: 10))
                    .overlay(RoundedRectangle(cornerRadius: 10).stroke(Theme.line))
                    .frame(minHeight: 120)
                Text("改完点「用这条」，复制后去微信粘贴。")
                    .font(.system(size: 12)).foregroundStyle(Theme.sub)
                Spacer()
            }
            .padding(16)
            .navigationTitle("改这条")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button("用这条") { onDone(text); dismiss() }
                }
            }
        }
        .presentationDetents([.medium])
    }
}

// MARK: - ＋面板（在输入栏下面）

struct AttachmentPanel: View {
    @Binding var showingImport: Bool
    @Binding var showingStickers: Bool
    @Binding var pickerItems: [PhotosPickerItem]
    var onClose: () -> Void

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 6), count: 4)

    var body: some View {
        LazyVGrid(columns: columns, spacing: 14) {
            PhotosPicker(selection: $pickerItems, maxSelectionCount: 9, matching: .images) {
                PanelTile(icon: "photo", label: "照片")
            }
            PanelTile(icon: "camera", label: "拍摄")
            PhotosPicker(selection: $pickerItems, maxSelectionCount: 9, matching: .images) {
                PanelTile(icon: "text.viewfinder", label: "截图识图")
            }
            Button { showingImport = true } label: {
                PanelTile(icon: "doc.text", label: "导入聊天")
            }
            Button { showingStickers = true } label: {
                PanelTile(icon: "face.smiling", label: "表情包")
            }
            Button { showingImport = true } label: {
                PanelTile(icon: "folder", label: "文件 ZIP")
            }
        }
        .padding(.horizontal, 14).padding(.top, 16).padding(.bottom, 22)
        .background(Theme.bg)
    }
}

struct PanelTile: View {
    let icon: String
    let label: String
    var body: some View {
        VStack(spacing: 7) {
            RoundedRectangle(cornerRadius: 12)
                .fill(Color.white)
                .frame(width: 60, height: 60)
                .overlay(Image(systemName: icon).font(.system(size: 24, weight: .light)).foregroundStyle(Theme.text))
            Text(label).font(.system(size: 11.5)).foregroundStyle(Theme.sub)
        }
    }
}
