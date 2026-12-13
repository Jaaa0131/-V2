import SwiftUI

@main
struct ChatCoachApp: App {
    @StateObject private var state = AppState()
    @Environment(\.scenePhase) private var scenePhase

    init() {
        QLog.installCrashHooks()
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(state)
                .preferredColorScheme(.dark)
        }
        .onChange(of: scenePhase) { _, phase in
            // 进后台卸模型：jetsam 不会等你保存状态。
            // 但生成中不能卸 —— unload 会 queue.sync 等解码线程，主线程跟着卡住（看门狗直接杀）。
            if phase == .background, !state.isGenerating { state.models.unload() }
            if phase == .active { state.models.refresh() }
        }
    }
}
