import Foundation

/// ② FeatureExtractor —— 16 正 + 9 负信号，全部布尔。
/// 每个判定都必须是确定性字符串规则，否则 Swift 与 Python 会对同一条消息给出不同结论。
struct Features {
    var map: [String: Bool] = [:]

    subscript(_ key: String) -> Bool { map[key] ?? false }

    /// 只输出为真的键，顺序按字典序（fixtures 比对用）
    var activeKeys: [String] { map.filter { $0.value }.keys.sorted() }
}

enum FeatureExtractor {
    static let inviteWords = ["出来", "见个面", "见一面", "约", "一起吃", "一起看", "来找我", "有空吗", "哪天", "周末"]
    static let careWords = ["早点睡", "注意身体", "别熬夜", "多穿", "吃饭了吗", "吃了吗", "照顾好", "辛苦", "别太累"]
    static let probeWords = ["你是不是", "你到底", "你对谁", "你身边", "你哪里", "凭什么", "那么多女生", "你女朋友"]
    /// 催 / 质问：形式是问句，实质是施压。命中时 askBack 不计分（Scorer 侧同）
    static let chaseWords = ["怎么这么久", "这么久都不", "为什么不回", "怎么不回", "干嘛不回",
                             "还不回", "现在才回", "还知道回", "去哪了", "人也找不到", "半天不回"]
    static let discloseWords = ["我觉得", "我感觉", "以前", "小时候", "家里", "爸妈", "前任", "其实",
                               "最近", "工作", "烦", "累", "难过", "开心", "压力"]
    static let excuseWords = ["忙", "加班", "有事", "没空", "改天", "下次吧", "再说吧"]
    static let excuseNegations = ["忙完", "结束", "好了", "下班"]
    static let formalWords = ["您好", "请问", "谢谢", "麻烦你", "不好意思", "客气"]
    static let thirdWords = ["我朋友", "我前男友", "有个男生", "别人", "其他人"]
    static let mediaWords = ["[图片]", "[照片]", "[视频]", "[语音]", "[动图]", "[表情]"]
    static let nickWords = ["宝贝", "宝", "亲爱的", "笨蛋", "傻子", "弟弟", "哥哥", "大叔", "小可爱", "老公", "老婆"]
    static let laughWords = ["哈哈", "嘿嘿", "嘻嘻", "hh", "233"]
    static let infoProbeWords = ["你多大", "你几岁", "你做什么", "你在哪", "你住", "你哪里的", "你什么工作"]

    static func extract(_ turns: [Turn], hour: Int? = nil) -> Features {
        let talks = turns.filter { $0.kind == "talk" }
        let hers = talks.filter { $0.side == "her" }
        let mine = talks.filter { $0.side == "me" }
        let win = Array(hers.suffix(EngineConfig.windowTurns))
        let last = hers.last?.text ?? ""
        let lastLen = TextNorm.cjkLen(last)

        func avg(_ xs: [Turn]) -> Double {
            let take = xs.suffix(3)
            guard !take.isEmpty else { return 0 }
            return Double(take.reduce(0) { $0 + TextNorm.cjkLen($1.text) }) / Double(take.count)
        }
        let herAvg = avg(hers)
        let myAvg = avg(mine)
        let priorHers = hers.dropLast().map(\.text).joined()
        let recentMine = mine.suffix(EngineConfig.windowTurns).map(\.text).joined()

        var f = Features()
        f.map["reply_length"] = lastLen >= EngineConfig.longReplyChars
        f.map["reply_speed"] = myAvg > 0 && herAvg >= myAvg * 1.2
        f.map["ask_back"] = TextNorm.isQuestion(last)
        f.map["self_disclose"] = TextNorm.hasAny(last, discloseWords) && last.contains("我")
        f.map["topic_extend"] = lastLen >= EngineConfig.extendReplyChars
            && ["，", "。", "；"].contains { last.contains($0) }
        f.map["emoji_emotion"] = last.contains { TextNorm.isEmoji($0) } || TextNorm.hasAny(last, laughWords)
            || last.trimmingCharacters(in: .whitespaces).hasSuffix("呀")
            || last.trimmingCharacters(in: .whitespaces).hasSuffix("啦")
            || last.trimmingCharacters(in: .whitespaces).hasSuffix("嘛")
        // Python 侧 TextNorm.isEmoji 是逐字符判，这里只要任一字符命中即真
        f.map["nickname"] = TextNorm.hasAny(last, nickWords)
        f.map["invite_initiative"] = TextNorm.hasAny(last, inviteWords)
        f.map["care"] = TextNorm.hasAny(last, careWords)
        f.map["test_probe"] = TextNorm.hasAny(last, probeWords)
        f.map["basic_info_probe"] = TextNorm.hasAny(last, infoProbeWords)
        f.map["media_share"] = TextNorm.hasAny(last, mediaWords)
        f.map["voice_note"] = last.contains("[语音]")
        f.map["video_or_call"] = last.contains("[视频]") || last.contains("打给我") || last.contains("视频")
        f.map["nickname_new"] = TextNorm.hasAny(last, nickWords) && !TextNorm.hasAny(priorHers, nickWords)
        f.map["initiates_contact"] = talks.count >= 3 && talks.first?.side == "her"
        f.map["established_intimacy"] = win.filter {
            TextNorm.hasAny($0.text, ["晚安", "想你", "抱"])
        }.count >= 2

        f.map["one_word"] = lastLen <= EngineConfig.oneWordMax
        f.map["slow_fade"] = false       // 无时间戳无法判；与 Python 一致
        f.map["no_ask_back"] = !win.contains { TextNorm.isQuestion($0.text) }
        f.map["topic_kill"] = (mine.last.map { TextNorm.cjkLen($0.text) } ?? 0) >= EngineConfig.extendReplyChars
            && lastLen <= EngineConfig.shortReplyChars
        f.map["read_no_reply"] = false
        f.map["excuse_stack"] = !mine.isEmpty
            && TextNorm.hasAny(recentMine, inviteWords)
            && TextNorm.hasAny(last, excuseWords)
            && !TextNorm.hasAny(last, excuseNegations)
        f.map["cold_formal"] = TextNorm.hasAny(last, formalWords)
        f.map["third_person"] = TextNorm.hasAny(last, thirdWords)
        f.map["chase_probe"] = TextNorm.hasAny(last, chaseWords)
        f.map["one_word_repeat"] = win.count >= 2
            && win.suffix(2).allSatisfy { TextNorm.cjkLen($0.text) <= EngineConfig.oneWordMax }
        return f
    }
}
