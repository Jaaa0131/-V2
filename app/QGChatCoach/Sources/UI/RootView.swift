import SwiftUI

/// 四 tab 骨架。消息 / 通讯录 / 发现 / 设置。
struct RootView: View {
    @EnvironmentObject private var store: ChatStore
    @State private var tab: Int = 0

    var body: some View {
        TabView(selection: $tab) {
            NavigationStack {
                ChatView()
                    .navigationDestination(for: UUID.self) { id in
                        ProfileView(girlID: id)
                    }
            }
            .tabItem { Label("消息", systemImage: "bubble.left.fill") }
            .tag(0)

            NavigationStack {
                ContactsView()
            }
            .tabItem { Label("通讯录", systemImage: "person.2.fill") }
            .tag(1)

            NavigationStack {
                DiscoverView()
            }
            .tabItem { Label("发现", systemImage: "safari.fill") }
            .tag(2)

            NavigationStack {
                SettingsView()
            }
            .tabItem { Label("设置", systemImage: "gearshape.fill") }
            .tag(3)
        }
        .tint(Theme.green)
        .task {
            // 模型状态与知识库的加载都在 ChatStore.init 里做过，这里只补一次刷新
            store.models.refresh()
        }
    }
}
