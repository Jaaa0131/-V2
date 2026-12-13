import Foundation

/// 分类页的数据来源：`kb_classify.json`。
///
/// 分类的「含义 / 信号 / 她要什么 / 别做 / 节奏 / 陷阱」全部来自课程抽取，不在这里写死，
/// 页面上只做排版。改口径只改 json，别改这个文件。
struct ClassifyCatalog: Decodable {
    struct Cls: Decodable, Identifiable {
        let code: String
        let name: String
        let def: String
        let signals: [String]
        let needs: [String]
        let turn_off: [String]
        let pace: String
        var id: String { code }
    }

    struct Axis: Decodable, Identifiable {
        let axis: String
        let conflict: String
        let classes: [Cls]
        var id: String { axis }
    }

    struct Combo: Decodable, Identifiable {
        let code: String
        let give: [String]
        let pace: String
        let trap: String
        var id: String { code }
        /// "TESTER+DENIER+REALIST" → ["TESTER","DENIER","REALIST"]
        var parts: [String] { code.split(separator: "+").map(String.init) }
    }

    struct Obsolete: Decodable {
        let advice: String
        let why: String
        let replace: String
    }

    struct Misjudge: Decodable {
        let pattern: String
        let consequence: String
        let early_warning: String
    }

    let source: [String]?
    let core: String?
    let axes: [Axis]
    let combinations: [Combo]
    let dynamic: [String]?
    let misjudge: [Misjudge]?
    let obsolete: [Obsolete]?

    static func load() -> ClassifyCatalog? {
        guard let data = BundleResource.data("kb_classify", "json") else { return nil }
        return try? JSONDecoder().decode(ClassifyCatalog.self, from: data)
    }

    /// 类别 code → 展示名（TESTER → 测试者）
    func classMeta(code: String) -> Cls? {
        for a in axes {
            if let c = a.classes.first(where: { $0.code == code }) { return c }
        }
        return nil
    }

    /// 八类 → 三段 code，用于查组合表的 give / pace / trap
    func combo(for type: GirlType) -> Combo? {
        let code = [
            type.axisTime == .tester ? "TESTER" : "INVESTOR",
            type.axisSex == .denier ? "DENIER" : "EXPLAINER",
            type.axisIdentity == .idealist ? "IDEALIST" : "REALIST"
        ].joined(separator: "+")
        return combinations.first { $0.code == code }
    }

    /// 某一类的「节奏」取该组合的 pace；组合表没有就退回轴推算
    func pace(for type: GirlType) -> String {
        combo(for: type)?.pace ?? type.tempoHint
    }
}
