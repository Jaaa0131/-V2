import SwiftUI

/// 三屏骨架（mockup 01/02/03 的落点）。复盘与知识库留占位 —— 先把「粘贴 → 出报」
/// 这条主动线跑通，其余屏在它稳定后接。
struct RootView: View {
    @EnvironmentObject private var state: AppState

    var body: some View {
        TabView {
            ComposeView()
                .tabItem { Label("教练", systemImage: "bubble.left.and.bubble.right") }
            HistoryView()
                .tabItem { Label("历史", systemImage: "clock.arrow.circlepath") }
            SettingsView()
                .tabItem { Label("设置", systemImage: "slider.horizontal.3") }
        }
        .tint(.accentColor)
    }
}
