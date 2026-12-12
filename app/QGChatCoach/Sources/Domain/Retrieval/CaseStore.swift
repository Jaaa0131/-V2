import Foundation

/// 案例池 —— 从 bundle 的 cases.jsonl 读 talk-only 案例。
/// 只解析一次，常驻内存；29 案例 / 5499 轮 ≈ 300KB 文本，压力可忽略。
final class CaseStore {
    static let shared = CaseStore()

    private(set) var cases: [String: [Turn]] = [:]
    private(set) var sources: [String: String] = [:]

    private init() {
        load()
    }

    private func load() {
        guard let url = BundleResource.url("cases", "jsonl"),
              let text = try? String(contentsOf: url, encoding: .utf8) else { return }
        for line in text.split(separator: "\n") {
            guard let data = line.data(using: .utf8),
                  let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let id = obj["id"] as? String else { continue }
            let rawTurns = (obj["turns"] as? [[String: Any]]) ?? []
            cases[id] = rawTurns.compactMap { t in
                guard let side = t["side"] as? String,
                      let txt = t["text"] as? String else { return nil }
                return Turn(side: side, text: txt, kind: t["kind"] as? String ?? "talk")
            }
            sources[id] = obj["source"] as? String ?? ""
        }
    }

    func turns(of id: String) -> [Turn] { cases[id] ?? [] }
}
