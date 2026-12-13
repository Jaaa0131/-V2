import Foundation

// MARK: - 三条轴

/// 时间线：她把择偶窗口当成「还要挑」还是「就他了」。
enum AxisTime: String, Codable, CaseIterable, Identifiable {
    case tester
    case investor
    var id: String { rawValue }
    var displayName: String { self == .tester ? "测试者" : "投资者" }
}

/// 性爱线：她怎么处理「想享受」和「怕被评价」。
enum AxisSex: String, Codable, CaseIterable, Identifiable {
    case denier
    case justifier
    var id: String { rawValue }
    var displayName: String { self == .denier ? "否认者" : "辩解者" }
}

/// 身份线：她要叙事（感觉）还是条件（现实）。
enum AxisIdentity: String, Codable, CaseIterable, Identifiable {
    case idealist
    case realist
    var id: String { rawValue }
    var displayName: String { self == .idealist ? "理想主义" : "现实主义" }
}

// MARK: - 八类（2³）

/// 课程主分类：三轴各二选一，共八类。
/// 判断顺序是硬约束：先判性爱线定快慢 → 再判时间线定给不给确定 → 再判身份线定怎么给。
/// 名字与轴取值对齐 notes/13_模块_女性分类与需求.md §2，别在这里改口径。
enum GirlType: String, Codable, CaseIterable, Identifiable {
    case player          // 测试者 · 否认者 · 理想主义
    case socialite       // 测试者 · 辩解者 · 理想主义
    case romantic        // 投资者 · 否认者 · 理想主义
    case cinderella      // 投资者 · 辩解者 · 理想主义
    case privateDancer   // 测试者 · 否认者 · 现实主义
    case fox             // 测试者 · 辩解者 · 现实主义
    case connoisseur     // 投资者 · 否认者 · 现实主义
    case modern          // 投资者 · 辩解者 · 现实主义

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .player: return "女玩家"
        case .socialite: return "交际花"
        case .romantic: return "浪漫女"
        case .cinderella: return "灰姑娘"
        case .privateDancer: return "私人舞者"
        case .fox: return "狐狸精"
        case .connoisseur: return "鉴赏家"
        case .modern: return "现代女性"
        }
    }

    var axisTime: AxisTime {
        switch self {
        case .player, .socialite, .privateDancer, .fox: return .tester
        case .romantic, .cinderella, .connoisseur, .modern: return .investor
        }
    }

    var axisSex: AxisSex {
        switch self {
        case .player, .romantic, .privateDancer, .connoisseur: return .denier
        case .socialite, .cinderella, .fox, .modern: return .justifier
        }
    }

    var axisIdentity: AxisIdentity {
        switch self {
        case .player, .socialite, .romantic, .cinderella: return .idealist
        case .privateDancer, .fox, .connoisseur, .modern: return .realist
        }
    }

    var axisSummary: String {
        "\(axisTime.displayName) · \(axisSex.displayName) · \(axisIdentity.displayName)"
    }

    /// 节奏：由三条轴推出来，不是每类单独写的口号。否认者只慢单点，不慢整体。
    var tempoHint: String {
        let fast = axisSex == .justifier
        let needsCertainty = axisTime == .investor
        if fast && needsCertainty { return "快，但一投入就是全投——别给半套承诺" }
        if fast { return "整体快，别追；她主动才行，追＝降格" }
        if needsCertainty { return "整体快，单点不跳：每次升级都要有台阶，慢在叙事完整" }
        return "整体快，单点不跳；她要的是被带领的画面感"
    }
}

// MARK: - 我要的（不是类型，是目标）

/// 「短期 / 长期」答的是我要什么，和八类正交。别把两者互相替代。
enum WantHorizon: String, Codable, CaseIterable, Identifiable {
    case short
    case long
    case undecided
    var id: String { rawValue }
    var displayName: String {
        switch self {
        case .short: return "短期"
        case .long: return "长期"
        case .undecided: return "还没定"
        }
    }
}

// MARK: - AB/CD：她此刻疑什么

/// 与八类正交的第二维：她被吸引之后卡在哪个疑点上。
enum SuspicionAxis: String, Codable, CaseIterable, Identifiable {
    case none
    case ab   // 疑「你是不是只想上床」
    case cd   // 疑「你是不是不会给确定」
    var id: String { rawValue }
    var displayName: String {
        switch self {
        case .none: return "无可判"
        case .ab: return "AB · 疑只想上床"
        case .cd: return "CD · 疑不给确定"
        }
    }
}
