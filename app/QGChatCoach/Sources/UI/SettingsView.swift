import SwiftUI

/// 设置：女生与关系 / 表情包 / 本地模型 / 数据。
/// 三个分类字段是「八类 + ABCD + 阶段」，长短已从界面撤掉。
struct SettingsView: View {
    @EnvironmentObject private var store: ChatStore
    @State private var showingImport = false
    @State private var showingStickers = false
    @State private var remoteDraft = RemoteConfig()

    var body: some View {
        List {
            Section("女生与关系") {
                NavigationLink {
                    ClassifyView()
                } label: {
                    row("默认分类", store.currentGirl?.type8?.displayName ?? "未判")
                }
                row("分类显示", "八类 + ABCD + 阶段")
                row("阶段口径", "S1–S5")
            }

            Section {
                row("已导入", "\(store.profiles.stickers.count) 张")
                Button { showingStickers = true } label: { row("导入表情包", "相册 / 文件") }
                Toggle("允许 AI 从库里挑", isOn: Binding(
                    get: { store.profiles.settings.allowStickerPick },
                    set: { store.profiles.settings.allowStickerPick = $0; store.profiles.save() }))
            } header: {
                Text("表情包")
            } footer: {
                Text("分不清情绪的表情包不会进候选；云端档开放后，AI 会联网找表情包并直接给出建议发送。")
            }

            Section {
                TextField("服务地址", text: $remoteDraft.baseURL)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                SecureField("API Key", text: $remoteDraft.apiKey)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                TextField("模型名", text: $remoteDraft.model)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                Toggle("启用云端模型", isOn: $remoteDraft.enabled)
                Button("保存并切换") { store.models.applyRemote(remoteDraft) }
                row("当前引擎", store.models.current.name)
            } header: {
                Text("云端模型（推荐）")
            } footer: {
                Text("DeepSeek：地址 api.deepseek.com，模型 deepseek-chat。同一套格式兼容其它 OpenAI 接口。")
                    .font(.system(size: 12))
            }

            Section("本地模型") {
                if let m = store.models.installed.first {
                    row(m.url.lastPathComponent, store.models.current.name)
                } else {
                    Text("还没导入 gguf。放 Application Support/Models/ 或点下面导入。")
                        .font(.system(size: 13)).foregroundStyle(Theme.sub)
                }
                Toggle("长上下文模式", isOn: Binding(
                    get: { store.models.longContextMode },
                    set: { store.models.longContextMode = $0 }))
                row("候选条数", "\(store.profiles.settings.candidateCount) 条（稳 / 进 / 退）")
            }

            Section("数据") {
                Button { showingImport = true } label: { row("导入聊天记录", "ZIP / 多张截图") }
                row("消息条数", "\(store.messages().count) 条")
                row("存档位置", "Application Support/QGChatCoach")
            }
        }
        .navigationTitle("设置")
        .onAppear { remoteDraft = store.models.remote }
        .sheet(isPresented: $showingImport) { ImportView() }
        .sheet(isPresented: $showingStickers) { StickerLibraryView() }
    }

    private func row(_ label: String, _ value: String) -> some View {
        HStack {
            Text(label).foregroundStyle(Theme.text)
            Spacer()
            Text(value).foregroundStyle(Theme.sub).font(.system(size: 14))
        }
    }
}
