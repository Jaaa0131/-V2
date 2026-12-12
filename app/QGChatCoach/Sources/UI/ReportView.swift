import SwiftUI

/// 八段式报告卡片。
/// 每条都标来源：规则算的写「规则」，模型写的写「模型」。用户要能分辨哪句可信。
struct ReportView: View {
    let report: CoachReport
    let snippets: [Snippet]

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            card("她这句在说什么") {
                Text("「\(report.lastHer)」")
                    .font(.body)
                if report.unclassified {
                    Text("没落在 20 类里 —— 走模型兜底，分数不动")
                        .font(.caption).foregroundStyle(.secondary)
                } else if let it = report.intents.first {
                    Text("\(it.code) · \(it.name)")
                        .font(.caption.monospaced()).foregroundStyle(.secondary)
                    if !it.wants.isEmpty {
                        Text("她要的是：\(it.wants)").font(.callout).padding(.top, 2)
                    }
                }
            }

            card("兴趣分") {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(String(format: "%.2f", report.score.raw))
                        .font(.system(size: 34, weight: .semibold, design: .rounded))
                    Text("/10 · \(report.score.band)")
                        .font(.callout).foregroundStyle(.secondary)
                }
                Text(report.score.bandAction).font(.callout).padding(.top, 2)
                if !report.score.signals.isEmpty {
                    FlowText(items: report.score.signals.map {
                        "\($0.key) \(String(format: "%+.1f", $0.weight))"
                    })
                    .padding(.top, 4)
                }
                if !report.score.notes.isEmpty {
                    Text(report.score.notes.joined(separator: "；"))
                        .font(.caption2).foregroundStyle(.secondary)
                }
                Text("规则算的").font(.caption2).foregroundStyle(.tertiary)
            }

            card("阶段") {
                Text("\(report.stage.id) · \(report.stage.name)").font(.body.weight(.medium))
                Text(report.stage.why).font(.caption).foregroundStyle(.secondary)
                if !report.stage.actions.isEmpty {
                    VStack(alignment: .leading, spacing: 4) {
                        ForEach(report.stage.actions, id: \.self) { a in
                            Text("· \(a)").font(.callout)
                        }
                    }.padding(.top, 4)
                }
            }

            card("现在该做") {
                if let s = report.intents.first?.strategy, !s.isEmpty {
                    ForEach(Array(s.prefix(3).enumerated()), id: \.offset) { i, line in
                        Text("\(i + 1). \(line)").font(.callout)
                    }
                } else {
                    Text("先接住她这句，别推进").font(.callout)
                }
            }

            card("三条回复") {
                if report.lines.isEmpty {
                    Text("没有可用台词 —— 先按阶段动作里的一条回").font(.callout)
                } else {
                    ForEach(Array(report.lines.prefix(3).enumerated()), id: \.offset) { i, line in
                        HStack(alignment: .top, spacing: 8) {
                            Text(["稳", "进", "退"][min(i, 2)])
                                .font(.caption2.weight(.bold))
                                .padding(.horizontal, 6).padding(.vertical, 2)
                                .background(Color.accentColor.opacity(0.18), in: Capsule())
                            Text(line).font(.callout)
                        }
                    }
                    Text(report.stateNote).font(.caption).foregroundStyle(.secondary)
                    Text("引擎：\(report.engineName)").font(.caption2).foregroundStyle(.tertiary)
                }
            }

            if !report.failures.isEmpty {
                card("失误预警") {
                    ForEach(report.failures) { f in
                        VStack(alignment: .leading, spacing: 2) {
                            Text("\(f.id) \(f.name)").font(.callout.weight(.medium))
                            if !f.fix.isEmpty {
                                Text(f.fix).font(.caption).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            }

            card("别做") {
                let avoids = report.intents.first?.avoid ?? []
                if avoids.isEmpty {
                    Text("别连发、别解释自己、别追问").font(.callout)
                } else {
                    ForEach(avoids, id: \.self) { a in Text("× \(a)").font(.callout) }
                }
            }

            card("下一步") {
                Text(report.stage.advanceCondition.isEmpty
                     ? "等她回一句再推进"
                     : "推进条件：\(report.stage.advanceCondition)")
                    .font(.callout)
                if let s = snippets.first {
                    Text("参考片段（\(s.caseID)）").font(.caption2).foregroundStyle(.tertiary).padding(.top, 6)
                    Text(s.text).font(.caption2).foregroundStyle(.secondary).lineLimit(6)
                }
            }
        }
    }

    private func card<C: View>(_ title: String, @ViewBuilder content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.footnote.weight(.semibold)).foregroundStyle(.secondary)
            content()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(Color(.secondarySystemBackground), in: RoundedRectangle(cornerRadius: 14))
    }
}

/// 简易换行标签流（信号列表用，省一个第三方依赖）
struct FlowText: View {
    let items: [String]
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            ForEach(Array(stride(from: 0, to: items.count, by: 3)), id: \.self) { start in
                HStack(spacing: 6) {
                    ForEach(items[start..<min(start + 3, items.count)], id: \.self) { s in
                        Text(s)
                            .font(.caption2.monospaced())
                            .padding(.horizontal, 6).padding(.vertical, 2)
                            .background(Color(.tertiarySystemBackground), in: Capsule())
                    }
                    Spacer(minLength: 0)
                }
            }
        }
    }
}
