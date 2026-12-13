import SwiftUI
import UniformTypeIdentifiers

/// 设置屏：模型文件管理 + 长上下文开关 + 热状态降档提示。
///
/// 模型导入走系统文件选择器而不是内置下载：2.5GB 文件进不了 App Store 审核，
/// 也让「模型来源」这件事留在用户手上。
struct SettingsView: View {
    @EnvironmentObject private var state: AppState
    @State private var importing = false
    @State private var showDeleteConfirm = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    if state.models.installed.isEmpty {
                        Text("没有模型文件")
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(state.models.installed) { f in
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(f.id).font(.callout).lineLimit(1)
                                    Text(String(format: "%.2f GB", f.sizeGB))
                                        .font(.caption2).foregroundStyle(.secondary)
                                }
                                Spacer()
                                if state.models.active?.id == f.id {
                                    Image(systemName: "checkmark.circle.fill").foregroundStyle(.green)
                                } else {
                                    Button(state.models.isLoading ? "加载中…" : "加载") {
                                        Task { await state.models.load(f) }
                                    }
                                    .buttonStyle(.bordered)
                                    .controlSize(.small)
                                    .disabled(state.models.isLoading)
                                }
                            }
                        }
                    }
                    Button {
                        importing = true
                    } label: {
                        Label("导入 .gguf", systemImage: "square.and.arrow.down")
                    }
                } header: {
                    Text("本地模型")
                } footer: {
                    Text("放 Application Support/Models/。可用内存需 ≥ 模型体积 ×1.35，否则会拒绝加载（后台被系统杀掉比加载失败更难受）。")
                }

                Section {
                    LabeledContent("状态", value: state.models.engineStatus)
                    LabeledContent("可用内存",
                                   value: String(format: "%.1f GB", state.models.availableMemoryGB()))
                    // models 是 AppState 里的 let，无法投影成 Binding；这里显式构造。
                    // 直接写 $state.models.longContextMode 会编译不过，而且即使能编，
                    // 两层 ObservableObject 嵌套也不会自动刷新视图。
                    Toggle("长上下文模式", isOn: Binding(
                        get: { state.models.longContextMode },
                        set: { state.models.longContextMode = $0 }
                    ))
                } header: {
                    Text("运行时")
                } footer: {
                    Text("长上下文模式把 Prompt 预算从 1.8k 提到 3k token，多带案例片段。8GB 机型建议关闭。")
                }

                Section {
                    LabeledContent("知识库", value: state.kbReady ? "已加载" : "缺失")
                    LabeledContent("意图规则", value: state.kbReady ? "20 类" : "—")
                    LabeledContent("失败模式", value: state.kbReady ? "命中即提示" : "—")
                } header: {
                    Text("知识库")
                } footer: {
                    Text("规则与案例编译进 bundle，离线可用。分数与阶段由规则算出，回复由模型写出，两者分开标注。")
                }

                Section {
                    Button("卸载模型释放内存") { state.models.unload() }
                    Button("清空历史", role: .destructive) { showDeleteConfirm = true }
                        .confirmationDialog("清空全部历史？", isPresented: $showDeleteConfirm) {
                            Button("清空", role: .destructive) { state.history.removeAll() }
                        }
                } footer: {
                    Text("App 不联网。没有账号，没有上报。")
                }
            }
            .navigationTitle("设置")
            .fileImporter(isPresented: $importing, allowedContentTypes: [.data]) { result in
                if case .success(let url) = result { importModel(from: url) }
            }
        }
    }

    private func importModel(from url: URL) {
        guard url.pathExtension.lowercased() == "gguf" else { return }
        let dest = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("Models", isDirectory: true)
            .appendingPathComponent(url.lastPathComponent)
        try? FileManager.default.createDirectory(at: dest.deletingLastPathComponent(),
                                                 withIntermediateDirectories: true)
        _ = url.startAccessingSecurityScopedResource()
        defer { url.stopAccessingSecurityScopedResource() }
        if FileManager.default.fileExists(atPath: dest.path) { try? FileManager.default.removeItem(at: dest) }
        try? FileManager.default.copyItem(at: url, to: dest)
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        var mutable = dest
        try? mutable.setResourceValues(values)
        state.models.refresh()
    }
}
