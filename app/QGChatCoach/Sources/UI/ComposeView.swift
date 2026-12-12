import SwiftUI

/// 输入屏：粘贴聊天 → 出报告。
///
/// 刻意不做「选择意图/选择阶段」这类控件：这四项判定必须是确定性的，
/// 让用户手改就把规则的权威性拆了（同一个「嗯」两次两个分，用户不会再信）。
struct ComposeView: View {
    @EnvironmentObject private var state: AppState
    @FocusState private var focused: Bool

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if !state.kbReady {
                        banner("知识库资源缺失：把 Resources/kb 打进 bundle", .red)
                    }

                    Text("粘贴她最近的聊天")
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(.secondary)

                    TextEditor(text: $state.rawInput)
                        .focused($focused)
                        .frame(minHeight: 150)
                        .padding(8)
                        .background(Color(.secondarySystemBackground), in: RoundedRectangle(cornerRadius: 12))
                        .overlay(alignment: .topLeading) {
                            if state.rawInput.isEmpty {
                                Text("我：在干嘛\n她：刚下班，累死了")
                                    .foregroundStyle(.tertiary)
                                    .padding(.horizontal, 13).padding(.vertical, 16)
                                    .allowsHitTesting(false)
                            }
                        }

                    HStack(spacing: 10) {
                        Button {
                            focused = false
                            Task { await state.generate() }
                        } label: {
                            HStack(spacing: 6) {
                                if state.isGenerating { ProgressView().controlSize(.small) }
                                Text(state.isGenerating ? "生成中" : "出报告")
                                    .font(.body.weight(.semibold))
                            }
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 12)
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(state.rawInput.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || state.isGenerating)

                        Button("只看打分") {
                            focused = false
                            state.analyzeOnly()
                        }
                        .buttonStyle(.bordered)
                        .padding(.vertical, 12)
                    }

                    if let err = state.errorText {
                        banner(err, .orange)
                    }
                    if !state.statusText.isEmpty {
                        banner(state.statusText, .blue)
                    }

                    if let rep = state.report {
                        ReportView(report: rep, snippets: state.snippets)
                    }
                }
                .padding(16)
            }
            .navigationTitle("聊天教练")
            .scrollDismissesKeyboard(.interactively)
        }
    }

    private func banner(_ text: String, _ color: Color) -> some View {
        Text(text)
            .font(.footnote)
            .padding(10)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(color.opacity(0.12), in: RoundedRectangle(cornerRadius: 10))
            .foregroundStyle(color)
    }
}
