import SwiftUI
import PhotosUI

/// 表情包库：自己往里放图，给每张标一个情绪。
/// 没标情绪的包不进候选（`Sticker.usable` 是闸门），所以这里最重要的是那个情绪选择。
struct StickerLibraryView: View {
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss
    @State private var pickerItems: [PhotosPickerItem] = []
    @State private var pending: [PickedSticker] = []
    @State private var editingSticker: Sticker?
    @State private var editedEmotions: Set<String> = []

    struct PickedSticker: Identifiable {
        let id = UUID()
        let name: String
        let image: UIImage
        var emotions: Set<String> = []
    }

    private let emotionChoices = ["开心", "委屈", "得意", "无语", "想你", "认错", "欠揍", "收尾"]

    var body: some View {
        NavigationStack {
            List {
                Section {
                    PhotosPicker(selection: $pickerItems, maxSelectionCount: 20, matching: .images) {
                        Label("从相册导入", systemImage: "square.and.arrow.down")
                    }
                } footer: {
                    Text("导入后给每张选一个情绪；选不出来的就先不放进来 —— 分不清情绪的表情包发出去最容易掉价。")
                }

                if !pending.isEmpty {
                    Section("待确认（\(pending.count)）") {
                        ForEach($pending) { $p in
                            VStack(alignment: .leading, spacing: 8) {
                                HStack(spacing: 10) {
                                    Image(uiImage: p.image)
                                        .resizable().scaledToFill()
                                        .frame(width: 54, height: 54)
                                        .clipShape(RoundedRectangle(cornerRadius: 6))
                                    Text(p.name).font(.system(size: 13.5))
                                    Spacer()
                                }
                                chips(selection: $p.emotions)
                            }
                        }
                        Button("全部保存（没选情绪的不存）") { savePending() }
                    }
                }

                Section("已导入（\(store.profiles.stickers.count)）") {
                    if store.profiles.stickers.isEmpty {
                        Text("还没有。先导入几张。").font(.system(size: 13)).foregroundStyle(Theme.sub)
                    }
                    ForEach(store.profiles.stickers) { s in
                        HStack(spacing: 10) {
                            Image(uiImage: loadImage(s.fileName) ?? UIImage())
                                .resizable().scaledToFill()
                                .frame(width: 46, height: 46)
                                .clipShape(RoundedRectangle(cornerRadius: 5))
                            VStack(alignment: .leading, spacing: 2) {
                                Text(s.name).font(.system(size: 14))
                                Text(s.usable ? s.emotions.joined(separator: " / ")
                                              : (s.unsendableReason ?? "没标情绪，不进候选"))
                                    .font(.system(size: 11.5))
                                    .foregroundStyle(s.usable ? Theme.sub : .orange)
                            }
                            Spacer()
                            Button {
                                editingSticker = s
                                editedEmotions = Set(s.emotions)
                            } label: { Image(systemName: "tag") }
                                .buttonStyle(.borderless)
                        }
                    }
                }
            }
            .navigationTitle("表情包")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) { Button("关闭") { dismiss() } }
            }
            .onChange(of: pickerItems) { _, items in
                guard !items.isEmpty else { return }
                Task { await load(items) }
            }
            .sheet(item: $editingSticker) { s in
                NavigationStack {
                    VStack(alignment: .leading, spacing: 14) {
                        Text("给「\(s.name)」选情绪").font(.system(size: 15, weight: .semibold))
                        chips(selection: $editedEmotions)
                        Button("清空 = 不进候选") {
                            editedEmotions = []
                        }
                        .font(.system(size: 13))
                        Spacer()
                    }
                    .padding(16)
                    .toolbar {
                        ToolbarItem(placement: .topBarTrailing) {
                            Button("保存") {
                                var copy = s
                                copy.emotions = Array(editedEmotions)
                                copy.unsendableReason = editedEmotions.isEmpty ? "没标情绪" : nil
                                store.profiles.addSticker(copy)
                                editingSticker = nil
                            }
                        }
                    }
                }
                .presentationDetents([.medium])
            }
        }
    }

    private func chips(selection: Binding<Set<String>>) -> some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                ForEach(emotionChoices, id: \.self) { e in
                    Button {
                        if selection.wrappedValue.contains(e) {
                            selection.wrappedValue.remove(e)
                        } else {
                            selection.wrappedValue.insert(e)
                        }
                    } label: {
                        Text(e)
                            .font(.system(size: 12))
                            .padding(.horizontal, 8).padding(.vertical, 4)
                            .background(selection.wrappedValue.contains(e) ? Theme.green.opacity(0.16) : Theme.line.opacity(0.5),
                                        in: RoundedRectangle(cornerRadius: 5))
                            .foregroundStyle(selection.wrappedValue.contains(e) ? Theme.green : Theme.sub)
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    private func load(_ items: [PhotosPickerItem]) async {
        var out: [PickedSticker] = []
        for (i, item) in items.enumerated() {
            guard let data = try? await item.loadTransferable(type: Data.self),
                  let img = UIImage(data: data) else { continue }
            out.append(PickedSticker(name: "表情\(store.profiles.stickers.count + i + 1)", image: img))
        }
        pickerItems = []
        pending.append(contentsOf: out)
    }

    private func savePending() {
        for p in pending where !p.emotions.isEmpty {
            guard let name = writeImage(p.image, name: p.name) else { continue }
            store.profiles.addSticker(Sticker(name: p.name, fileName: name,
                                              source: .imported, emotions: Array(p.emotions)))
        }
        pending = []
    }

    private func stickerDir() -> URL? {
        guard let base = FileManager.default.urls(for: .applicationSupportDirectory,
                                                  in: .userDomainMask).first else { return nil }
        let dir = base.appendingPathComponent("Stickers", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private func writeImage(_ img: UIImage, name: String) -> String? {
        guard let dir = stickerDir(), let data = img.pngData() else { return nil }
        let fn = "\(name)-\(UUID().uuidString.prefix(6)).png"
        do {
            try data.write(to: dir.appendingPathComponent(fn))
            return fn
        } catch { return nil }
    }

    private func loadImage(_ fileName: String) -> UIImage? {
        guard let dir = stickerDir() else { return nil }
        return UIImage(contentsOfFile: dir.appendingPathComponent(fileName).path)
    }
}
