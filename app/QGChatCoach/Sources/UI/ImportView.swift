import SwiftUI
import PhotosUI
import UniformTypeIdentifiers

/// 导入聊天记录：多张截图或一个 ZIP。
/// 一张截图里她左右两侧的气泡会被切开、按纵向顺序落下来；多张之间按「图内时间戳 → 文件名 → 图内顺序」拼。
/// 拼错了可以上下挪，挪完再导入 —— 排序错一次，后面所有分析都是错的。
struct ImportView: View {
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss

    @State private var pickerItems: [PhotosPickerItem] = []
    @State private var parsed: [ParsedScreenshot] = []
    @State private var busy = false
    @State private var zipName = ""
    @State private var showingFiles = false
    @State private var errorText: String?

    var body: some View {
        NavigationStack {
            List {
                sourceSection
                if !parsed.isEmpty {
                    parsedSection
                    commitSection
                }
                errorSection
            }
            .navigationTitle("导入聊天记录")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("关闭") { dismiss() }
                }
            }
            .fileImporter(isPresented: $showingFiles,
                          allowedContentTypes: [.zip, .plainText, .data],
                          allowsMultipleSelection: false) { result in
                handleFile(result)
            }
            .onChange(of: pickerItems) { _, items in
                guard !items.isEmpty else { return }
                Task { await loadScreenshots(items) }
            }
        }
    }

    // 拆成小段：整块 body 交给类型检查器一次推，会超时（CI 报 ImportView.swift:19 unable to type-check）。
    private var totalMessages: Int {
        parsed.reduce(0) { partial, item in partial + item.messages.count }
    }

    @ViewBuilder
    private var sourceSection: some View {
        Section {
            PhotosPicker(selection: $pickerItems, maxSelectionCount: 9, matching: .images) {
                Label("选截图（最多 9 张）", systemImage: "photo.stack")
            }
            Button {
                showingFiles = true
            } label: {
                Label(zipLabel, systemImage: "doc.zipper")
            }
        } footer: {
            Text("截图按微信气泡左右分她说/我说；ZIP 里的图片按文件名自然序切。识别不出文字的那张会标出来，可单独删掉。")
        }
    }

    private var zipLabel: String {
        zipName.isEmpty ? "选 ZIP" : "ZIP：" + zipName
    }

    @ViewBuilder
    private var parsedSection: some View {
        Section("识别结果（\(totalMessages) 条）") {
            ForEach(Array(parsed.enumerated()), id: \.element.id) { pair in
                row(index: pair.offset, item: pair.element)
            }
            Button("自动重排") {
                parsed = ScreenshotImporter.order(parsed)
            }
        }
    }

    @ViewBuilder
    private func row(index: Int, item: ParsedScreenshot) -> some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                Text(item.name).font(.system(size: 14))
                Text(subtitle(item)).font(.system(size: 11.5)).foregroundStyle(Theme.sub)
            }
            Spacer()
            HStack(spacing: 4) {
                Button {
                    move(index, by: -1)
                } label: {
                    Image(systemName: "arrow.up")
                }
                .disabled(index == 0)

                Button {
                    move(index, by: 1)
                } label: {
                    Image(systemName: "arrow.down")
                }
                .disabled(index == parsed.count - 1)

                Button(role: .destructive) {
                    parsed.remove(at: index)
                } label: {
                    Image(systemName: "trash")
                }
            }
            .buttonStyle(.borderless)
        }
    }

    @ViewBuilder
    private var commitSection: some View {
        Section {
            Button {
                commit()
            } label: {
                Text(busy ? "导入中…" : "导入这 \(parsed.count) 张")
                    .frame(maxWidth: .infinity)
            }
            .disabled(busy)
        }
    }

    @ViewBuilder
    private var errorSection: some View {
        if let text = errorText {
            Section {
                Text(text).font(.system(size: 13)).foregroundStyle(.red)
            }
        }
    }

    private func subtitle(_ p: ParsedScreenshot) -> String {
        var parts: [String] = []
        if let s = p.stamp {
            let f = DateFormatter(); f.dateFormat = "MM-dd HH:mm"
            parts.append(f.string(from: s))
        }
        parts.append("\(p.messages.count) 条")
        let her = p.messages.filter { $0.side == .her }.count
        parts.append("她 \(her) / 我 \(p.messages.count - her)")
        return parts.joined(separator: " · ")
    }

    private func move(_ i: Int, by d: Int) {
        let j = i + d
        guard parsed.indices.contains(j) else { return }
        parsed.swapAt(i, j)
    }

    private func loadScreenshots(_ items: [PhotosPickerItem]) async {
        busy = true
        defer { busy = false }
        guard let girlID = store.currentGirlID ?? store.currentGirl?.id else {
            errorText = "先选一个女生再导入"
            return
        }
        var out: [ParsedScreenshot] = []
        for (i, item) in items.enumerated() {
            do {
                guard let data = try await item.loadTransferable(type: Data.self),
                      let img = UIImage(data: data) else { continue }
                out.append(try await ScreenshotImporter.parse(name: "截图\(i + 1)", image: img, girlID: girlID))
            } catch {
                errorText = "第 \(i + 1) 张没读出文字：\(error.localizedDescription)"
            }
        }
        pickerItems = []
        parsed = ScreenshotImporter.order(parsed + out)
    }

    private func handleFile(_ result: Result<[URL], Error>) {
        guard case .success(let urls) = result, let url = urls.first else { return }
        let got = url.startAccessingSecurityScopedResource()
        defer { if got { url.stopAccessingSecurityScopedResource() } }
        zipName = url.lastPathComponent

        guard let girlID = store.currentGirlID ?? store.currentGirl?.id else {
            errorText = "先选一个女生再导入"
            return
        }
        do {
            let entries = try ZipReader.readImages(at: url)
            let images = entries.compactMap { e -> (name: String, image: UIImage)? in
                guard let img = UIImage(data: e.data) else { return nil }
                return (e.name, img)
            }
            guard !images.isEmpty else {
                errorText = "ZIP 里没有图片（只支持 png/jpg 不加密的包）"
                return
            }
            Task {
                busy = true
                var out: [ParsedScreenshot] = []
                for img in images {
                    if let p = try? await ScreenshotImporter.parse(name: img.name, image: img.image,
                                                                  girlID: girlID) {
                        out.append(p)
                    }
                }
                busy = false
                parsed = ScreenshotImporter.order(parsed + out)
            }
        } catch {
            errorText = "解压失败：\(error.localizedDescription)"
        }
    }

    private func commit() {
        guard !parsed.isEmpty else { return }
        busy = true
        let ordered = ScreenshotImporter.order(parsed)
        let all = ordered.flatMap(\.messages)
        store.profiles.appendMessages(all)
        busy = false
        dismiss()
        if let last = all.last(where: { $0.side == .her }) {
            Task { await store.generateCandidates(for: last) }
        }
    }
}
