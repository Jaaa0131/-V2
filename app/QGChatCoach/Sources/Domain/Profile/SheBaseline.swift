import Foundation

/// 她的底子：课程里的 AB/CD 四型。
///
/// 与八类正交 —— 八类答「她怎么走」（我该用什么节奏），底子答「她是什么人」（我该怎么读她）。
/// 来源：extracts/02_女性双向分类系统.md、extracts/03_精准女性分类如何区分ABCD女学员必听.md。
/// 别拿性经历数量去推，那是课程明确点掉的做法（kb_classify.json 的 obsolete 段）。
enum SheBaseline: String, Codable, CaseIterable, Identifiable {
    case a   // 明骚
    case b   // 暗骚
    case c   // 有经验但观念保守
    case d   // 无经验

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .a: return "A 明骚"
        case .b: return "B 暗骚"
        case .c: return "C 有经验保守"
        case .d: return "D 无经验"
        }
    }

    var shortName: String {
        switch self {
        case .a: return "A"
        case .b: return "B"
        case .c: return "C"
        case .d: return "D"
        }
    }

    /// 一句话：她怎么处理「想享受」和「怕被评价」
    var oneLine: String {
        switch self {
        case .a: return "资源多、圈子大、敢展示；用吸引力换生存价值，容易升级但难确定关系。"
        case .b: return "一样爱玩，只是圈子窄；对你放得开，但绝不公开。"
        case .c: return "谈过、知道自己要什么，观念上要稳定与尊重；抗拒轻浮。"
        case .d: return "没经验，紧张、需要完整流程；跳过铺垫就等于出局。"
        }
    }

    /// 识别信号：不同场景同时命中三个才判
    var signals: [String] {
        switch self {
        case .a: return ["朋友圈高频自拍与身材照", "异性点赞评论多且模糊", "说「追我的人不少」", "约会地点挑贵的但不主动付", "对资源型话题反应快"]
        case .b: return ["有只发小范围的小号", "只对你放得开，公开场合保持距离", "拒绝公开但有身体接触", "对「被别人看到」很敏感"]
        case .c: return ["承认过恋爱与亲密经历", "主动谈条件、稳定性、家人", "抗拒轻浮玩笑", "要你给确定的态度"]
        case .d: return ["回避任何身体与性话题", "紧张时话变多或变少", "需要完整流程才肯见面", "对「进度」没概念"]
        }
    }

    var dontDo: [String] {
        switch self {
        case .a: return ["用资源砸", "试图独占", "把她当清纯型慢慢来"]
        case .b: return ["当她是保守型就慢热等待", "在公开场合逼近", "替她做曝光决定"]
        case .c: return ["拿套路试探", "催进度", "回避谈现实条件"]
        case .d: return ["直接升级", "玩笑过界", "让她在没准备时做选择"]
        }
    }

    /// 底子 × 八类的交叉提醒：同一类女生，底子不同，第一句话的落点不同
    func caution(for type: GirlType) -> String {
        switch (self, type.axisTime) {
        case (.a, .tester): return "两个都在挑：只给稀缺感，不给承诺，别当她的候选名单之一。"
        case (.a, .investor): return "她在收敛，你要让她觉得收敛值得：给稳定，不给比较。"
        case (.b, .tester): return "圈子窄所以更怕失去：慢在公开，快在私下的情绪对接。"
        case (.b, .investor): return "她只对你放开，别把这份独享当谈资。"
        case (.c, .tester): return "她要先确认你不是玩咖：先给边界与尊重，再谈推进。"
        case (.c, .investor): return "她要确定，最怕反复：一次说清，之后不改口。"
        case (.d, .tester): return "「测试」多半是紧张不是算计：把选择变简单，别给开放式问题。"
        case (.d, .investor): return "流程一步都不能跳：每一步都让她有台阶。"
        }
    }
}
