import SwiftUI

/// 女生资料：三个字段（八类 / ABCD / 阶段）在最上面，下面是关系进度、下一步、AI 分析与可手改的基础信息。
/// 手动改过的条目会盖住 AI 结论，原始推断留着可回溯。
struct ProfileView: View {
    let girlID: UUID?
    @EnvironmentObject private var store: ChatStore
    @State private var editingBasics = false
    @State private var editingText = ""
    @State private var editingKey = ""
    @State private var showingClassify = false

    private var girl: GirlProfile? {
        if let girlID, let g = store.profiles.girl(id: girlID) { return g }
        return store.currentGirl
    }

    var body: some View {
        Group {
            if let g = girl {
                ScrollView {
                    VStack(spacing: 12) {
                        headerCard(g)
                        progressCard(g)
                        nextStepCard(g)
                        analysisCard(g)
                        basicsCard(g)
                    }
                    .padding(.horizontal, 12)
                    .padding(.vertical, 10)
                }
                .background(Theme.bg)
                .navigationTitle("女生资料")
                .navigationDestination(isPresented: $showingClassify) { ClassifyView() }
                .sheet(isPresented: $editingBasics) {
                    BasicsSheet(girl: g) { updated in store.saveGirl(updated) }
                }
                .sheet(isPresented: Binding(get: { !editingKey.isEmpty },
                                            set: { if !$0 { editingKey = "" } })) {
                    TextEditSheet(title: editingKey, text: $editingText) { newText in
                        var copy = g
                        copy.overrides[editingKey] = newText
                        store.saveGirl(copy)
                        editingKey = ""
                    }
                }
            } else {
                ContentUnavailableView("还没有女生档案", systemImage: "person.crop.circle.badge.plus")
            }
        }
    }

    // MARK: 头部

    private func headerCard(_ g: GirlProfile) -> some View {
        HStack(alignment: .top, spacing: 12) {
            RoundedRectangle(cornerRadius: 10)
                .fill(Theme.avatarColor(g.name))
                .frame(width: 62, height: 62)
                .overlay(Text(String(g.name.prefix(1)))
                    .font(.system(size: 26, weight: .semibold)).foregroundStyle(.white))
            VStack(alignment: .leading, spacing: 6) {
                Text(g.name).font(.system(size: 19, weight: .semibold))
                Text([g.alias.isEmpty ? nil : "备注：\(g.alias)",
                      g.region.isEmpty ? nil : g.region,
                      g.channel.isEmpty ? nil : "认识：\(g.channel)"]
                        .compactMap { $0 }.joined(separator: " · "))
                    .font(.system(size: 12.5)).foregroundStyle(Theme.sub)
                HStack(spacing: 6) {
                    ForEach(g.chips, id: \.0) { chip in
                        Text(chip.0)
                            .font(.system(size: 11.5))
                            .padding(.horizontal, 7).padding(.vertical, 3)
                            .background(chip.1 ? Theme.green.opacity(0.14) : Theme.line.opacity(0.6),
                                        in: RoundedRectangle(cornerRadius: 4))
                            .foregroundStyle(chip.1 ? Theme.green : Theme.sub)
                    }
                    Button {
                        showingClassify = true
                    } label: {
                        Image(systemName: "square.grid.2x2")
                            .font(.system(size: 11.5)).foregroundStyle(Theme.sub)
                    }
                }
            }
            Spacer()
        }
        .padding(14)
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 12))
    }

    // MARK: 关系进度

    private func progressCard(_ g: GirlProfile) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("关系进度").font(.system(size: 15, weight: .semibold))
            SegmentedProgress(value: g.score / 10)
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text(g.score > 0 ? String(format: "%.2f", g.score) : "—")
                    .font(.system(size: 34, weight: .semibold))
                Text("/ 10").font(.system(size: 13)).foregroundStyle(Theme.sub)
                Spacer()
                if let b = g.baseline {
                    Text(b.shortName).font(.system(size: 12)).foregroundStyle(Theme.sub)
                }
            }
            Text(g.stageID.isEmpty ? "还没算过阶段" : "\(g.stageID) · 由规则算出")
                .font(.system(size: 12)).foregroundStyle(Theme.faint)
        }
        .padding(14)
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 12))
    }

    // MARK: 下一步

    private func nextStepCard(_ g: GirlProfile) -> some View {
        let rep = store.lastReport
        return VStack(alignment: .leading, spacing: 8) {
            Text("下一步").font(.system(size: 15, weight: .semibold))
            if let rep {
                ForEach(rep.stage.actions.prefix(3), id: \.self) { a in
                    HStack(alignment: .top, spacing: 6) {
                        Text("·").foregroundStyle(Theme.sub)
                        Text(a).font(.system(size: 14))
                    }
                }
                if !rep.failures.isEmpty {
                    Text("别做：\(rep.failures.prefix(2).map(\.name).joined(separator: " / "))")
                        .font(.system(size: 13))
                        .foregroundStyle(Color(red: 0.80, green: 0.22, blue: 0.18))
                }
                Text("推进条件：\(rep.stage.advanceCondition)")
                    .font(.system(size: 12.5)).foregroundStyle(Theme.sub)
            } else {
                Text("先贴一句她的话，这里会给出这一步该做什么。")
                    .font(.system(size: 13)).foregroundStyle(Theme.sub)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 12))
    }

    // MARK: AI 分析

    private func analysisCard(_ g: GirlProfile) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Text("AI 分析").font(.system(size: 15, weight: .semibold))
                if !g.derived.isEmpty {
                    Text("来自 \(g.derived.first?.evidenceChats ?? 0) 条对话")
                        .font(.system(size: 11)).foregroundStyle(.white)
                        .padding(.horizontal, 6).padding(.vertical, 2)
                        .background(Theme.sub, in: RoundedRectangle(cornerRadius: 4))
                }
            }
            if g.derived.isEmpty {
                Text("再聊几轮，这里会写下她的性格、兴趣点、雷区。")
                    .font(.system(size: 13)).foregroundStyle(Theme.sub)
            } else {
                ForEach(g.derived) { d in
                    HStack(alignment: .top, spacing: 8) {
                        Text(d.key).font(.system(size: 13, weight: .semibold))
                        Text(g.text(for: d.key) ?? d.text)
                            .font(.system(size: 14))
                            .foregroundStyle(g.isOverridden(d.key) ? Theme.green : Theme.text)
                        Spacer(minLength: 4)
                        Button {
                            editingKey = d.key
                            editingText = g.text(for: d.key) ?? d.text
                        } label: {
                            Image(systemName: "pencil").font(.system(size: 12)).foregroundStyle(Theme.faint)
                        }
                    }
                }
                Text("手改过的条目会盖住默认结论，原始推断仍保留。")
                    .font(.system(size: 11.5)).foregroundStyle(Theme.faint)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 12))
    }

    // MARK: 基础信息

    private func basicsCard(_ g: GirlProfile) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("基础信息（可编辑）")
                .font(.system(size: 13)).foregroundStyle(Theme.faint)
                .padding(.horizontal, 14).padding(.bottom, 6)

            row("八类（主分类）", g.type8?.displayName ?? "未判", chevron: true) { showingClassify = true }
            row("ABCD 底子", g.baseline?.shortName ?? "未判", chevron: true) { editingBasics = true }
            row("星座 · 生日", [g.zodiac, g.birthdayText].filter { !$0.isEmpty }.joined(separator: " · "),
                chevron: true) { editingBasics = true }
            row("身高 / 体重", bodyText(g), chevron: true) { editingBasics = true }
            row("认识时间 · 渠道", [g.metAt, g.channel].filter { !$0.isEmpty }.joined(separator: " · "),
                chevron: true) { editingBasics = true }
        }
        .padding(.vertical, 10)
        .background(Theme.cell, in: RoundedRectangle(cornerRadius: 12))
        .padding(.bottom, 20)
    }

    private func bodyText(_ g: GirlProfile) -> String {
        var parts: [String] = []
        if let h = g.heightCm { parts.append("\(Int(h))cm") }
        if let w = g.weightKg { parts.append("\(Int(w))kg") }
        return parts.joined(separator: " / ")
    }

    private func row(_ label: String, _ value: String, chevron: Bool = false,
                     action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack {
                Text(label).font(.system(size: 15)).foregroundStyle(Theme.text)
                Spacer()
                Text(value.isEmpty ? "—" : value).font(.system(size: 14)).foregroundStyle(Theme.sub)
                if chevron { Text("›").foregroundStyle(Theme.faint) }
            }
            .padding(.horizontal, 14).padding(.vertical, 12)
        }
        .buttonStyle(.plain)
        .overlay(alignment: .bottom) {
            Rectangle().fill(Theme.line).frame(height: 0.5).padding(.leading, 14)
        }
    }
}

// MARK: - 进度条

struct SegmentedProgress: View {
    let value: Double
    var segments: Int = 6

    var body: some View {
        HStack(spacing: 3) {
            ForEach(0..<segments, id: \.self) { i in
                RoundedRectangle(cornerRadius: 3)
                    .fill(Double(i) / Double(segments) < value ? Theme.green : Theme.line)
                    .frame(height: 6)
            }
        }
    }
}

// MARK: - 基础信息编辑

struct BasicsSheet: View {
    let girl: GirlProfile
    var onSave: (GirlProfile) -> Void
    @Environment(\.dismiss) private var dismiss

    @State private var baseline: SheBaseline?
    @State private var zodiac = ""
    @State private var birthday = ""
    @State private var height = ""
    @State private var weight = ""
    @State private var channel = ""

    var body: some View {
        NavigationStack {
            Form {
                Section("ABCD 底子（她的自有属性）") {
                    Picker("底子", selection: $baseline) {
                        Text("未判").tag(SheBaseline?.none)
                        ForEach(SheBaseline.allCases) { b in
                            Text("\(b.rawValue.uppercased()) \(b.displayName)").tag(SheBaseline?.some(b))
                        }
                    }
                    if let b = baseline {
                        Text(b.oneLine).font(.system(size: 12.5)).foregroundStyle(Theme.sub)
                    }
                }
                Section("基础") {
                    TextField("星座", text: $zodiac)
                    TextField("生日（自由文本）", text: $birthday)
                    TextField("身高 cm", text: $height).keyboardType(.decimalPad)
                    TextField("体重 kg", text: $weight).keyboardType(.decimalPad)
                    TextField("认识渠道", text: $channel)
                }
            }
            .navigationTitle("编辑基础信息")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .topBarTrailing) {
                    Button("保存") {
                        var g = girl
                        g.baseline = baseline
                        g.zodiac = zodiac
                        g.birthdayText = birthday
                        g.heightCm = Double(height)
                        g.weightKg = Double(weight)
                        g.channel = channel
                        onSave(g)
                        dismiss()
                    }
                }
            }
            .onAppear {
                baseline = girl.baseline
                zodiac = girl.zodiac
                birthday = girl.birthdayText
                height = girl.heightCm.map { String(Int($0)) } ?? ""
                weight = girl.weightKg.map { String(Int($0)) } ?? ""
                channel = girl.channel
            }
        }
    }
}

struct TextEditSheet: View {
    let title: String
    @Binding var text: String
    var onSave: (String) -> Void
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            VStack {
                TextEditor(text: $text)
                    .font(.system(size: 15))
                    .padding(8)
                    .background(Theme.cell, in: RoundedRectangle(cornerRadius: 10))
                    .frame(minHeight: 120)
                    .padding(16)
                Spacer()
            }
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) { Button("保存") { onSave(text); dismiss() } }
            }
        }
        .presentationDetents([.medium])
    }
}
