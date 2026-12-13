import SwiftUI

/// 通讯录：一个人一行，右上角加人。按最近一条消息时间倒序。
struct ContactsView: View {
    @EnvironmentObject private var store: ChatStore
    @State private var adding = false
    @State private var newName = ""

    var body: some View {
        List {
            ForEach(store.profiles.sortedGirls()) { g in
                Button {
                    store.select(g.id)
                } label: {
                    HStack(spacing: 12) {
                        RoundedRectangle(cornerRadius: 8)
                            .fill(Theme.avatarColor(g.name))
                            .frame(width: 44, height: 44)
                            .overlay(Text(String(g.name.prefix(1)))
                                .font(.system(size: 18, weight: .semibold)).foregroundStyle(.white))
                        VStack(alignment: .leading, spacing: 3) {
                            HStack(spacing: 6) {
                                Text(g.name).font(.system(size: 16, weight: .medium))
                                if let t = g.type8 {
                                    Text(t.displayName).font(.system(size: 10.5))
                                        .padding(.horizontal, 5).padding(.vertical, 1)
                                        .background(Theme.green.opacity(0.12), in: RoundedRectangle(cornerRadius: 3))
                                        .foregroundStyle(Theme.green)
                                }
                                if let b = g.baseline {
                                    Text(b.shortName).font(.system(size: 10.5))
                                        .foregroundStyle(Theme.sub)
                                }
                            }
                            Text(g.score > 0 ? "\(String(format: "%.2f", g.score)) / 10 · \(g.stageID)"
                                             : (g.channel.isEmpty ? "还没聊过" : g.channel))
                                .font(.system(size: 12)).foregroundStyle(Theme.sub)
                        }
                        Spacer()
                        if g.unread > 0 {
                            Text("\(g.unread)").font(.system(size: 11, weight: .semibold))
                                .foregroundStyle(.white)
                                .padding(5)
                                .background(Color(red: 0.90, green: 0.24, blue: 0.22), in: Circle())
                        }
                    }
                }
                .buttonStyle(.plain)
                .swipeActions {
                    Button(role: .destructive) {
                        store.profiles.removeGirl(g.id)
                    } label: { Label("删除", systemImage: "trash") }
                }
            }
        }
        .listStyle(.plain)
        .navigationTitle("通讯录")
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button { newName = ""; adding = true } label: { Image(systemName: "plus") }
            }
        }
        .alert("加一个人", isPresented: $adding) {
            TextField("名字 / 备注", text: $newName)
            Button("取消", role: .cancel) {}
            Button("确定") {
                let n = newName.trimmingCharacters(in: .whitespaces)
                guard !n.isEmpty else { return }
                _ = store.addGirl(name: n)
            }
        }
    }
}
