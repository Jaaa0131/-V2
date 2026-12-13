import SwiftUI

/// 八类分页：三轴组合成八类，每一类给出「她要什么 / 信号 / 别做 / 节奏」。
/// 二级页里的段落全部来自 kb_classify.json，页面只排版。
struct ClassifyView: View {
    @EnvironmentObject private var store: ChatStore
    @State private var detail: GirlType?

    private var catalog: ClassifyCatalog? { store.catalog }

    var body: some View {
        List {
            Section {
                Text("三条轴各两档，2×2×2 组成八类：时间线定「给不给确定」，性爱线定「快还是慢」，身份线定「怎么给」。")
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.sub)
            }

            ForEach(AxisSex.allCases) { sex in
                Section(sex.displayName + " · 判快慢") {
                    ForEach(GirlType.allCases.filter { $0.axisSex == sex }) { t in
                        Button {
                            detail = t
                        } label: {
                            TypeRow(type: t, catalog: catalog, selected: store.currentGirl?.type8 == t)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }

            if let dyn = catalog?.dynamic, !dyn.isEmpty {
                Section("会变的，不钉死") {
                    ForEach(dyn.prefix(5), id: \.self) { d in
                        Text(d).font(.system(size: 13)).foregroundStyle(Theme.sub)
                    }
                }
            }

            if let obs = catalog?.obsolete, !obs.isEmpty {
                Section("过时用法") {
                    ForEach(obs, id: \.advice) { o in
                        VStack(alignment: .leading, spacing: 3) {
                            Text(o.advice).font(.system(size: 13, weight: .semibold))
                            Text("为什么不行：\(o.why)").font(.system(size: 12.5)).foregroundStyle(Theme.sub)
                            Text("换成：\(o.replace)").font(.system(size: 12.5)).foregroundStyle(Theme.green)
                        }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle("八大类")
        .navigationBarTitleDisplayMode(.inline)
        .sheet(item: $detail) { t in
            ClassifyDetailView(type: t)
        }
    }
}

struct TypeRow: View {
    let type: GirlType
    let catalog: ClassifyCatalog?
    let selected: Bool

    var body: some View {
        HStack(spacing: 10) {
            RoundedRectangle(cornerRadius: 6)
                .fill(Theme.avatarColor(type.displayName))
                .frame(width: 30, height: 30)
                .overlay(Text(String(type.displayName.prefix(1)))
                    .font(.system(size: 14, weight: .semibold)).foregroundStyle(.white))
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    Text(type.displayName).font(.system(size: 15, weight: .medium))
                    if selected {
                        Text("当前").font(.system(size: 10.5)).foregroundStyle(Theme.green)
                            .padding(.horizontal, 5).padding(.vertical, 1)
                            .background(Theme.green.opacity(0.12), in: RoundedRectangle(cornerRadius: 3))
                    }
                }
                Text(catalog?.combo(for: type)?.pace ?? type.tempoHint)
                    .font(.system(size: 12)).foregroundStyle(Theme.sub).lineLimit(1)
            }
            Spacer()
            Text("›").foregroundStyle(Theme.faint)
        }
    }
}

struct ClassifyDetailView: View {
    let type: GirlType
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss

    private var catalog: ClassifyCatalog? { store.catalog }
    private var combo: ClassifyCatalog.Combo? { catalog?.combo(for: type) }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(type.displayName).font(.system(size: 22, weight: .semibold))
                        Text(type.axisSummary).font(.system(size: 12.5)).foregroundStyle(Theme.sub)
                    }

                    if let c = combo {
                        block("她要什么", c.give)
                        key("节奏", c.pace)
                        key("陷阱", c.trap, tint: Color(red: 0.80, green: 0.22, blue: 0.18))
                    }

                    ForEach(catalog?.axes ?? [], id: \.axis) { axis in
                        let code = axisCode(type: type, axis: axis.axis)
                        if let cls = axis.classes.first(where: { $0.code == code }) {
                            key("\(axis.axis)：\(cls.name)", cls.def)
                            block("信号", cls.signals)
                            block("踩雷", cls.turn_off, tint: Color(red: 0.80, green: 0.22, blue: 0.18))
                        }
                    }

                    if let b = store.currentGirl?.baseline {
                        Divider().overlay(Theme.line)
                        key("ABCD 底子：\(b.shortName)", b.oneLine)
                    }

                    Button {
                        store.setType8(type)
                        dismiss()
                    } label: {
                        Text(store.currentGirl?.type8 == type ? "已经是这一类" : "用这个分类")
                            .frame(maxWidth: .infinity).padding(.vertical, 12)
                            .background(store.currentGirl?.type8 == type ? Theme.line : Theme.green,
                                        in: RoundedRectangle(cornerRadius: 10))
                            .foregroundStyle(store.currentGirl?.type8 == type ? Theme.sub : .white)
                    }
                    .disabled(store.currentGirl?.type8 == type)
                }
                .padding(16)
            }
            .background(Theme.bg)
            .navigationTitle("类别说明")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) { Button("关闭") { dismiss() } }
            }
        }
    }

    private func axisCode(type: GirlType, axis: String) -> String {
        switch axis {
        case "时间线": return type.axisTime == .tester ? "TESTER" : "INVESTOR"
        case "性爱线": return type.axisSex == .denier ? "DENIER" : "EXPLAINER"
        case "身份线": return type.axisIdentity == .idealist ? "IDEALIST" : "REALIST"
        default: return ""
        }
    }

    private func key(_ label: String, _ value: String, tint: Color = Theme.text) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(label).font(.system(size: 12)).foregroundStyle(Theme.faint)
            Text(value).font(.system(size: 14.5)).foregroundStyle(tint)
        }
    }

    private func block(_ title: String, _ items: [String], tint: Color = Theme.text) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title).font(.system(size: 13, weight: .semibold)).foregroundStyle(tint)
            ForEach(items.prefix(5), id: \.self) { s in
                HStack(alignment: .top, spacing: 6) {
                    Text("·").foregroundStyle(tint)
                    Text(s).font(.system(size: 14)).foregroundStyle(tint)
                }
            }
        }
    }
}
