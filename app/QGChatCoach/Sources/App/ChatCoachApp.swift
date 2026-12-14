import SwiftUI

@main
struct ChatCoachApp: App {
    @StateObject private var store = ChatStore()
    @Environment(\.scenePhase) private var scenePhase

    init() {
        QLog.installCrashHooks()
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(store)
                .preferredColorScheme(.light)
        }
        .onChange(of: scenePhase) { _, phase in
            // 进后台才卸模型：jetsam 不会等你保存状态。
            // 生成中绝不卸 —— unload 会 queue.sync 等解码线程，主线程跟着卡住（看门狗直接杀）。
            if phase == .background, !store.generating { store.models.unload() }
            if phase == .active {
                store.models.refresh()
                Task { _ = await store.models.reloadIfNeeded() }
            }
        }
    }
}
