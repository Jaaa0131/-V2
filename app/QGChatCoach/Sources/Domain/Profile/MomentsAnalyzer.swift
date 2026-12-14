import Foundation

/// 朋友圈内容 → 情绪 / 可聊点（话题方向）/ 别碰 / 建议。
/// 纯规则，不调模型：朋友圈字本来就少，3B 容易硬编成「接话」，
/// 这里给的是「读到了什么、可以往哪聊」，不是三条回复。
struct MomentsAnalysis {
    var keywords: [String] = []
    var mood: String = ""
    var topics: [String] = []
    var avoid: [String] = []
    var advice: String = ""
}

enum MomentsAnalyzer {

    private static let moodTable: [(keys: [String], label: String)] = [
        (["崩", "烦", "丧", "累死", "好累", "心累", "难受", "哭", "emo", "无语", "绝了"], "低气压 / 在吐槽"),
        (["加班", "熬夜", "通宵", "赶工", "开会", "忙死", "忙到"], "忙 / 被工作压着"),
        (["哈哈", "开心", "快乐", "舒服", "爽", "太好了", "终于"], "轻快"),
        (["吃", "饭", "火锅", "奶茶", "咖啡", "甜品", "烧烤"], "吃喝"),
        (["旅行", "出游", "海边", "爬山", "露营", "徒步", "风景"], "在外面玩"),
        (["健身", "跑步", "瑜伽", "游泳", "撸铁", "打球"], "运动"),
        (["电影", "演唱会", "展览", "追剧", "书", "音乐", "话剧"], "文艺 / 在看点什么"),
        (["猫", "狗", "兔", "宠物"], "宠物")
    ]

    private static let directionTable: [(keys: [String], text: String)] = [
        (["加班", "工作", "项目", "开会", "老板", "上班", "同事"],
         "工作压力：先接住她的累，别问细节、别给建议"),
        (["猫", "狗", "兔", "宠物"],
         "宠物：问她怎么遇到它的、平时黏不黏人，比夸可爱更能聊下去"),
        (["露营", "旅行", "徒步", "海边", "爬山", "景区", "出游", "走走"],
         "出去玩：问她自己搭帐篷 / 踩了什么坑，别问「好玩吗」"),
        (["吃", "饭", "奶茶", "火锅", "咖啡", "甜品", "烧烤"],
         "吃的：问哪家店、什么口味，比「好吃吗」接得住"),
        (["健身", "跑步", "瑜伽", "游泳", "撸铁", "打球"],
         "运动：问她练什么、在哪练，别评价身材"),
        (["电影", "剧", "书", "音乐", "演唱会", "展览", "话剧"],
         "在看的东西：问她最近追的那一部，别说教"),
        (["朋友", "闺蜜", "聚会", "生日", "约"],
         "她身边的事：顺口问那天谁去了、玩到几点"),
        (["失眠", "睡", "熬夜", "睡不着"],
         "作息：一句关心就够，别连环追问")
    ]

    static func analyze(_ text: String, anchors: [String]) -> MomentsAnalysis {
        var out = MomentsAnalysis()
        out.keywords = anchors
        out.mood = moodLabel(for: text)
        out.topics = topics(for: text, anchors: anchors)
        out.avoid = avoidList(for: text)
        out.advice = advice(topics: out.topics)
        return out
    }

    private static func moodLabel(for text: String) -> String {
        for row in moodTable where row.keys.contains(where: { text.contains($0) }) {
            return row.label
        }
        return "中性 / 看不出明显情绪"
    }

    private static func topics(for text: String, anchors: [String]) -> [String] {
        var out: [String] = []
        for row in directionTable where row.keys.contains(where: { text.contains($0) }) {
            out.append(row.text)
        }
        // 命中的实词里再补最多两条「她主动提的」，避免只剩模板
        var leftover: [String] = []
        for w in anchors where w.count >= 2 && !out.contains(where: { $0.contains(w) }) {
            leftover.append(w)
        }
        for w in leftover.prefix(2) {
            out.append("「\(w)」是她自己提的：问一句具体的，别展开评价")
        }
        return Array(out.prefix(4))
    }

    private static func avoidList(for text: String) -> [String] {
        var out: [String] = []
        if ["累", "加班", "烦", "崩", "丧", "忙"].contains(where: { text.contains($0) }) {
            out.append("她在吐槽时别讲道理、别给方案，也别追问几点下班")
        }
        if ["健身", "跑步", "自拍", "身材", "瑜伽", "游泳"].contains(where: { text.contains($0) }) {
            out.append("别评价她的身材和长相")
        }
        if ["喝", "酒", "蹦迪", "夜"].contains(where: { text.contains($0) }) {
            out.append("带她喝酒 / 夜里出门这类话题，先别自己提")
        }
        out.append("别一次连问三个问题——一次一个，等她回")
        return Array(out.prefix(3))
    }

    private static func advice(topics: [String]) -> String {
        if topics.isEmpty {
            return "这条朋友圈没读出可聊的点；先去聊天里找她主动提过的事，别硬开。"
        }
        return "先挑一个你最熟的聊点问一句具体的；聊得动再往下，别一条朋友圈连开三个话题。"
    }
}
