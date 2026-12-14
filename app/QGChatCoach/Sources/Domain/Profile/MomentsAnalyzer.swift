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
        (["电影", "剧", "书", "音乐", "演唱会", "展览", "话剧", "音乐节", "巡演"],
         "演出 / 展览：问她抢票难不难、最近还想看谁的现场"),
        (["城市", "码头", "公园", "地标", "老街", "博物馆", "打卡"],
         "她去过的地方：问那座城哪最好逛、吃了什么"),
        (["朋友", "闺蜜", "聚会", "生日", "约"],
         "她身边的事：顺口问那天谁去了、玩到几点"),
        (["失眠", "睡", "熬夜", "睡不着"],
         "作息：一句关心就够，别连环追问")
    ]

    /// 抽出来的词里这些不算可聊点（语气词、朋友圈界面字样、时间词）
    private static let noiseWords: Set<String> = [
        "不难", "感受", "置顶", "月", "年", "今天", "昨天", "朋友", "自己", "感觉",
        "真的", "一点", "还是", "已经", "因为", "所以", "但是", "然后", "这样", "那样",
        "时候", "现在", "知道", "觉得", "有点", "其实", "这个", "那个"
    ]

    static func analyze(_ text: String, anchors: [String]) -> MomentsAnalysis {
        var out = MomentsAnalysis()
        let cleaned = clean(anchors)
        out.keywords = cleaned
        out.mood = moodLabel(for: text)
        out.topics = topics(for: text, anchors: cleaned)
        out.avoid = avoidList(for: text)
        out.advice = advice(topics: out.topics)
        return out
    }

    /// 截图 OCR 出来的词一半是界面字和时间，先脏：
    /// 单字、数字/字母混杂、语气词一律不算可聊点。
    private static func clean(_ anchors: [String]) -> [String] {
        var out: [String] = []
        for w in anchors {
            if w.count < 2 { continue }
            if noiseWords.contains(w) { continue }
            if w.contains(where: { $0.isNumber || $0.isASCII }) { continue }
            if out.contains(w) { continue }
            out.append(w)
        }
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

    /// 模型给出的四字段接进规则版：模型非空就用它，空/占位的字段保留规则版。
    /// 3B 的 mood 偶尔写成话题名、avoid 偶尔只回「别碰」，这些都不收。
    static func merge(model obj: [String: Any], into rule: MomentsAnalysis) -> MomentsAnalysis? {
        var out = rule
        var used = false
        func text(_ v: Any?) -> String {
            (v as? String)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        }
        func list(_ v: Any?, max: Int, limit: Int) -> [String] {
            let arr = (v as? [Any])?.compactMap { $0 as? String } ?? []
            var res: [String] = []
            for raw in arr {
                let s = raw.trimmingCharacters(in: .whitespacesAndNewlines)
                if s.isEmpty || s.count > max { continue }
                if s == "别碰" || s == "无" || s == "暂无" { continue }
                if res.contains(s) { continue }
                res.append(s)
                if res.count >= limit { break }
            }
            return res
        }

        let mood = text(obj["mood"])
        if mood.count <= 14 && !mood.isEmpty && !["别碰", "无", "中性"].contains(mood) {
            out.mood = mood
            used = true
        }
        let topics = list(obj["topics"], max: 26, limit: 3)
        if !topics.isEmpty {
            out.topics = topics
            used = true
        }
        let avoid = list(obj["avoid"], max: 30, limit: 2)
        if !avoid.isEmpty {
            out.avoid = avoid
            used = true
        }
        let adv = text(obj["advice"])
        if adv.count >= 4 && adv.count <= 60 {
            out.advice = adv
            used = true
        }
        return used ? out : nil
    }
}
