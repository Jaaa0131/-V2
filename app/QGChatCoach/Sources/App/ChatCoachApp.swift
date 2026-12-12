import SwiftUI

@main
struct ChatCoachApp: App {
    @StateObject private var state = AppState()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(state)
                .preferredColorScheme(.dark)
        }
        .onChange(of: scenePhase) { _, phase in
            // 进后台立刻卸模型：jetsam 不会等你保存状态
            if phase == .background { state.models.unload() }
            if phase == .active { state.models.refresh() }
        }
    }
}
