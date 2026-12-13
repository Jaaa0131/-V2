import SwiftUI

/// 「展开分析」抽屉：她在干什么 / 她要什么 / 这阶段允许到哪 / 现在该做 / 别做 / 推进条件。
/// 数据全部来自规则报告，模型只负责写那三条回复 —— 所以这里不会出现编造的结论。
struct AnalysisSheet: View {
    let message: ChatMessage
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss

    private var report: CoachReport? { store.analysis(for: message) }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    header

                    if let rep = report {
                        row("她在做什么", rep.intents.first?.herState ?? "这句话没落在 20 类里")
                        row("她实际要什么", rep.intents.first?.wants ?? "先别下结论，多给一句再看")
                        row("这阶段允许到哪", "\(rep.stage.name) — \(rep.stage.goal)")

                        section("现在该做") {
                            ForEach(rep.stage.actions.prefix(4), id: \.self) { a in
                                bullet(a)
                            }
                        }

                        if !rep.failures.isEmpty {
                            section("别做", tint: Color(red: 0.80, green: 0.22, blue: 0.18)) {
                                ForEach(rep.failures.prefix(3), id: \.id) { f in
                                    bullet("\(f.name)：\(f.scene)", tint: Color(red: 0.80, green: 0.22, blue: 0.18))
                                }
                            }
                        }

                        section("推进条件") {
                            Text(rep.stage.advanceCondition)
                                .font(.system(size: 14.5))
                                .foregroundStyle(Theme.text)
                        }

                        Divider().overlay(Theme.line)

                        HStack(spacing: 6) {
                            Text("引擎：\(rep.engineName) · \(rep.elapsedMS) ms")
                            Spacer()
                            Text("\(rep.score.raw, specifier: "%.2f") / 10 · \(rep.score.band)")
                        }
                        .font(.system(size: 11.5))
                        .foregroundStyle(Theme.faint)

                        Text("分数与阶段由规则算出，回复由模型写出，两者分开标注。")
                            .font(.system(size: 11.5))
                            .foregroundStyle(Theme.faint)
                    } else {
                        Text("这条还没有分析。重发一次她的话就会重算。")
                            .font(.system(size: 13))
                            .foregroundStyle(Theme.sub)
                    }
                }
                .padding(16)
            }
            .background(Theme.bg)
            .navigationTitle("「\(message.text)」的分析")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) { Button("关闭") { dismiss() } }
            }
        }
        .presentationDetents([.medium, .large])
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("「\(message.text)」")
                .font(.system(size: 16, weight: .semibold))
            if let rep = report {
                Text("\(rep.intents.first?.name ?? "未分类") · \(rep.stage.name)")
                    .font(.system(size: 12.5))
                    .foregroundStyle(Theme.sub)
            }
        }
    }

    private func row(_ label: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(label).font(.system(size: 12)).foregroundStyle(Theme.faint)
            Text(value).font(.system(size: 14.5)).foregroundStyle(Theme.text)
        }
    }

    private func section<C: View>(_ title: String, tint: Color = Theme.text,
                                  @ViewBuilder content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.system(size: 13, weight: .semibold)).foregroundStyle(tint)
            content()
        }
    }

    private func bullet(_ s: String, tint: Color = Theme.text) -> some View {
        HStack(alignment: .top, spacing: 6) {
            Text("·").foregroundStyle(tint)
            Text(s).font(.system(size: 14)).foregroundStyle(tint)
        }
    }
}
