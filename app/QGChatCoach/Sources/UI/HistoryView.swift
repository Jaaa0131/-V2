import SwiftUI

/// 历史屏：本地只留最近 200 条，JSON 落 Application Support。
struct HistoryView: View {
    @EnvironmentObject private var state: AppState

    var body: some View {
        NavigationStack {
            Group {
                if state.history.isEmpty {
                    ContentUnavailableView(
                        "还没有记录",
                        systemImage: "clock.arrow.circlepath",
                        description: Text("在「教练」里粘贴一段聊天，报告会留在这里")
                    )
                } else {
                    List(state.history) { rep in
                        NavigationLink {
                            ScrollView {
                                ReportView(report: rep, snippets: [])
                                    .padding(16)
                            }
                            .navigationTitle(rep.lastHer)
                            .navigationBarTitleDisplayMode(.inline)
                        } label: {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(rep.lastHer).font(.callout).lineLimit(1)
                                HStack(spacing: 6) {
                                    Text(String(format: "%.1f", rep.score.raw))
                                        .font(.caption.monospaced())
                                    Text(rep.score.band).font(.caption)
                                    Text("·").font(.caption)
                                    Text(rep.stage.id).font(.caption)
                                    Spacer()
                                    Text(rep.createdAt.formatted(date: .omitted, time: .shortened))
                                        .font(.caption2).foregroundStyle(.secondary)
                                }
                            }
                        }
                    }
                }
            }
            .navigationTitle("历史")
        }
    }
}
