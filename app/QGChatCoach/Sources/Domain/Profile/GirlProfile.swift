import Foundation

// MARK: - AI 推断项

/// 资料里由 AI 从对话 / 朋友圈推出来的条目。
/// 手动纠正写进 GirlProfile.overrides，展示时 override 优先，原始推断留着可回溯。
struct DerivedInsight: Codable, Identifiable, Hashable {
    var id: UUID = UUID()
    /// 性格 / 兴趣点 / 雷区 / 近期状态 / 建议
    var key: String
    var text: String
    /// 依据多少条对话、几张朋友圈，用来标「这条结论有多硬」
    var evidenceChats: Int = 0
    var evidenceMoments: Int = 0
    var updatedAt: Date = Date()

    enum CodingKeys: String, CodingKey {
        case id, key, text, evidenceChats, evidenceMoments, updatedAt
    }

    init(key: String, text: String, evidenceChats: Int = 0, evidenceMoments: Int = 0) {
        self.key = key
        self.text = text
        self.evidenceChats = evidenceChats
        self.evidenceMoments = evidenceMoments
    }
}

// MARK: - 女生档案

/// 一个人一条档案。手动字段与 AI 推断字段分开存：手动的永不被告知覆盖。
struct GirlProfile: Codable, Identifiable, Hashable {
    var id: UUID = UUID()
    var name: String
    var alias: String = ""          // 备注
    var region: String = ""
    var channel: String = ""        // 认识渠道
    var metAt: String = ""          // 认识时间（自由文本，别硬造日期）
    var zodiac: String = ""
    var birthdayText: String = ""
    var heightCm: Double? = nil
    var weightKg: Double? = nil

    /// 八类主分类；nil 表示还没判出来
    var type8: GirlType? = nil
    /// ABCD 底子；与八类正交，是她的自有属性
    var baseline: SheBaseline? = nil
    var typeNote: String = ""
    /// 我要的（短期 / 长期）—— 与八类正交，不互相顶替
    var want: WantHorizon = .undecided
    /// 她此刻疑什么
    var suspicion: SuspicionAxis = .none

    /// 规则算出来的阶段与分数（由 CoachEngine 回写，不是手填）
    var stageID: String = ""
    var score: Double = 0

    var derived: [DerivedInsight] = []
    /// key -> 手动纠正后的文字；key 与 DerivedInsight.key 同名
    var overrides: [String: String] = [:]

    var unread: Int = 0
    var createdAt: Date = Date()
    var updatedAt: Date = Date()
    var lastMessageAt: Date? = nil

    enum CodingKeys: String, CodingKey {
        case id, name, alias, region, channel, metAt, zodiac, birthdayText, heightCm, weightKg
        case type8, baseline, typeNote, want, suspicion, stageID, score, derived, overrides
        case unread, createdAt, updatedAt, lastMessageAt
    }

    init(name: String) {
        self.name = name
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decodeIfPresent(UUID.self, forKey: .id) ?? UUID()
        name = try c.decodeIfPresent(String.self, forKey: .name) ?? ""
        alias = try c.decodeIfPresent(String.self, forKey: .alias) ?? ""
        region = try c.decodeIfPresent(String.self, forKey: .region) ?? ""
        channel = try c.decodeIfPresent(String.self, forKey: .channel) ?? ""
        metAt = try c.decodeIfPresent(String.self, forKey: .metAt) ?? ""
        zodiac = try c.decodeIfPresent(String.self, forKey: .zodiac) ?? ""
        birthdayText = try c.decodeIfPresent(String.self, forKey: .birthdayText) ?? ""
        heightCm = try c.decodeIfPresent(Double.self, forKey: .heightCm)
        weightKg = try c.decodeIfPresent(Double.self, forKey: .weightKg)
        type8 = try c.decodeIfPresent(GirlType.self, forKey: .type8)
        baseline = try c.decodeIfPresent(SheBaseline.self, forKey: .baseline)
        typeNote = try c.decodeIfPresent(String.self, forKey: .typeNote) ?? ""
        want = try c.decodeIfPresent(WantHorizon.self, forKey: .want) ?? .undecided
        suspicion = try c.decodeIfPresent(SuspicionAxis.self, forKey: .suspicion) ?? .none
        stageID = try c.decodeIfPresent(String.self, forKey: .stageID) ?? ""
        score = try c.decodeIfPresent(Double.self, forKey: .score) ?? 0
        derived = try c.decodeIfPresent([DerivedInsight].self, forKey: .derived) ?? []
        overrides = try c.decodeIfPresent([String: String].self, forKey: .overrides) ?? [:]
        unread = try c.decodeIfPresent(Int.self, forKey: .unread) ?? 0
        createdAt = try c.decodeIfPresent(Date.self, forKey: .createdAt) ?? Date()
        updatedAt = try c.decodeIfPresent(Date.self, forKey: .updatedAt) ?? Date()
        lastMessageAt = try c.decodeIfPresent(Date.self, forKey: .lastMessageAt)
    }

    /// 显示用：手动纠正优先，否则用 AI 推断
    func text(for key: String) -> String? {
        if let manual = overrides[key], !manual.isEmpty { return manual }
        return derived.first { $0.key == key }?.text
    }

    func isOverridden(_ key: String) -> Bool {
        if let manual = overrides[key] { return !manual.isEmpty }
        return false
    }

    /// 三个字段的展示串：八类 · ABCD · 阶段（长短不再出现在这里）
    var categorySummary: String {
        var parts: [String] = []
        if let t = type8 { parts.append(t.displayName) }
        if let b = baseline { parts.append(b.shortName) }
        if !stageID.isEmpty { parts.append(stageID) }
        if parts.isEmpty && !typeNote.isEmpty { parts.append(typeNote) }
        return parts.joined(separator: " · ")
    }

    /// 短 chips 用
    var chips: [(String, Bool)] {
        var out: [(String, Bool)] = []
        if let t = type8 { out.append((t.displayName, true)) }
        if let b = baseline { out.append((b.shortName, false)) }
        if !stageID.isEmpty { out.append((stageID, false)) }
        return out
    }
}
