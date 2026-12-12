import Foundation

/// ① ChatParser —— 把粘贴的整段聊天拆成轮。
///
/// 规则与 engine_ref.py 的 parse_chat 完全一致：带前缀走前缀；无前缀行继承
/// 上一轮 side（微信复制多为一轮一行）；时间戳行与系统提示行丢弃。
enum ChatParser {
    private static let prefixMe = try! NSRegularExpression(pattern: #"^\s*(我|me|自己|本人)\s*[:：]\s*"#)
    private static let prefixHer = try! NSRegularExpression(pattern: #"^\s*(她|对方|女方|女生|ta|TA|他)\s*[:：]\s*"#)
    private static let tsLine = try! NSRegularExpression(pattern: #"^\s*(\d{4}[-/年])?\d{1,2}[-/月]\d{1,2}日?\s*(\d{1,2}:\d{2})?\s*$"#)
    private static let sysLine = try! NSRegularExpression(
        pattern: #"^\s*(以上是打招呼的内容|你已添加了|消息已发出|撤回了一条消息|\[系统消息\])"#)

    private static func matches(_ re: NSRegularExpression, _ s: String) -> Bool {
        re.firstMatch(in: s, range: NSRange(s.startIndex..., in: s)) != nil
    }

    private static func strip(_ re: NSRegularExpression, _ s: String) -> String {
        re.stringByReplacingMatches(in: s, range: NSRange(s.startIndex..., in: s), withTemplate: "")
    }

    static func parse(_ raw: String) -> [Turn] {
        var turns: [Turn] = []
        var lastSide = "her"
        for line in raw.components(separatedBy: .newlines) {
            let s = line.trimmingCharacters(in: .whitespaces)
            if s.isEmpty || matches(tsLine, s) || matches(sysLine, s) { continue }
            let side: String
            let text: String
            if matches(prefixMe, s) {
                side = "me"; text = strip(prefixMe, s)
            } else if matches(prefixHer, s) {
                side = "her"; text = strip(prefixHer, s)
            } else {
                side = lastSide; text = s
            }
            let t = text.trimmingCharacters(in: .whitespaces)
            if t.isEmpty { continue }
            turns.append(Turn(side: side, text: t))
            lastSide = side
        }
        return turns
    }
}
