import SwiftUI

/// 消息页：像微信的会话列表——一个人一行，点进去才是聊天页。
struct MessagesListView: View {
    @EnvironmentObject private var store: ChatStore

    var body: some View {
        List {
            ForEach(store.profiles.sortedGirls()) { g in
                NavigationLink {
                    ChatView()
                        .onAppear { store.select(g.id) }
                } label: {
                    row(g)
                }
                .swipeActions {
                    Button(role: .destructive) {
                        store.profiles.removeGirl(g.id)
                    } label: { Label("删除", systemImage: "trash") }
                }
            }
        }
        .listStyle(.plain)
        .navigationTitle("消息")
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    _ = store.addGirl(name: "新的人")
                } label: { Image(systemName: "plus") }
            }
        }
        .overlay {
            if store.profiles.sortedGirls().isEmpty {
                Text("还没有人，点右上角 + 加一个")
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.sub)
            }
        }
    }

    private func row(_ g: GirlProfile) -> some View {
        let msgs = store.profiles.messages(for: g.id)
        let last = msgs.last
        return HStack(spacing: 12) {
            Avatar(name: g.name, size: 46)
            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 6) {
                    Text(g.name).font(.system(size: 16, weight: .medium))
                    if let t = g.type8 {
                        Text(t.displayName).font(.system(size: 10.5))
                            .foregroundStyle(Theme.sub)
                    }
                    Spacer(minLength: 4)
                    Text(timeText(last?.sentAt ?? g.lastMessageAt))
                        .font(.system(size: 11)).foregroundStyle(Theme.sub)
                }
                HStack(spacing: 6) {
                    Text(preview(last))
                        .font(.system(size: 13))
                        .foregroundStyle(Theme.sub)
                        .lineLimit(1)
                    Spacer(minLength: 4)
                    if g.unread > 0 {
                        Text("\(g.unread)")
                            .font(.system(size: 11, weight: .semibold))
                            .foregroundStyle(.white)
                            .padding(.horizontal, 6).padding(.vertical, 2)
                            .background(Color(red: 0.90, green: 0.24, blue: 0.22), in: Capsule())
                    }
                }
            }
        }
        .padding(.vertical, 4)
    }

    private func preview(_ m: ChatMessage?) -> String {
        guard let m else { return "还没有消息" }
        let body: String
        switch m.kind {
        case .text: body = m.text
        case .sticker: body = "[表情包]"
        case .image: body = "[图片]"
        case .screenshot: body = "[截图]"
        }
        return m.side == .me ? "我：\(body)" : body
    }

    private func timeText(_ date: Date?) -> String {
        guard let date else { return "" }
        let cal = Calendar.current
        let f = DateFormatter()
        if cal.isDateInToday(date) {
            f.dateFormat = "HH:mm"
        } else if cal.isDateInYesterday(date) {
            return "昨天"
        } else {
            f.dateFormat = "M/d"
        }
        return f.string(from: date)
    }
}
