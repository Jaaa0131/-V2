import SwiftUI

/// 界面色板：照微信的取值，不另造一套。
/// 微信的绿只用于「我」的气泡与主按钮，别拿去做强调色到处涂。
enum Theme {
    static let bg = Color(red: 0.93, green: 0.93, blue: 0.94)          // #EDEDED
    static let cell = Color.white
    static let line = Color(red: 0.86, green: 0.86, blue: 0.87)
    static let text = Color(red: 0.11, green: 0.11, blue: 0.12)
    static let sub = Color(red: 0.53, green: 0.55, blue: 0.58)
    static let faint = Color(red: 0.68, green: 0.70, blue: 0.73)
    static let green = Color(red: 0.03, green: 0.76, blue: 0.38)       // #07C160
    static let bubbleMe = green
    static let bubbleHer = Color.white
    static let warn = Color(red: 0.86, green: 0.24, blue: 0.20)
    static let card = Color(red: 0.98, green: 0.98, blue: 0.98)

    /// 头像底色：名字取色，同一个人颜色稳定
    static func avatarColor(_ name: String) -> Color {
        let palette: [Color] = [
            Color(red: 0.85, green: 0.48, blue: 0.46),
            Color(red: 0.36, green: 0.72, blue: 0.48),
            Color(red: 0.82, green: 0.62, blue: 0.28),
            Color(red: 0.42, green: 0.60, blue: 0.85),
            Color(red: 0.55, green: 0.47, blue: 0.78),
            Color(red: 0.35, green: 0.68, blue: 0.70)
        ]
        var hash = 0
        for u in name.unicodeScalars { hash = (hash &* 31 &+ Int(u.value)) & 0x7fffffff }
        return palette[hash % palette.count]
    }

    static let bubbleRadius: CGFloat = 6
}
