import Foundation

/// Mock 引擎 —— 不加载模型，按提示词里的规则信息拼一份合格的 JSON。
///
/// 它不是玩具：模拟器、CI、以及用户没导入模型时的降级路径都走它。
/// 输出必须能被 OutputValidator 通过，且语气按 稳/进/退 三档分开，
/// 这样才能验证「三条回复 + 生成链」的完整链路。
///
/// 它会刻意做得「有点糙」：优先复用她的原话 —— 正好触发 GenerationPipeline 的复读判定，
/// 让重写与兜底这两段在 CI 里也被真实走一遍，而不是只跑主路径。
final class MockEngine: LLMEngine {
    let name = "mock"
    var isLoaded = true
    var isMock: Bool { true }

    func load(path: URL?, config: GenerationConfig) throws {}

    func generate(prompt: String, maxTokens: Int, temperature: Double,
                  onToken: ((String) -> Void)? = nil) async throws -> String {
        let her = extractTag(prompt, tag: "her")
            ?? extractLastHer(prompt)
        let intent = extractField(prompt, key: "意图")
        let words = extractAnchors(prompt)

        // 重写请求只回一条
        if prompt.contains("{\"reply\"") {
            let one = words.first.map { "刚你说的\($0)这事，我记下了" } ?? "行，这事我记着"
            let out = "{\"reply\": \"\(esc(one))\"}"
            onToken?(out)
            return out
        }

        // 主生成：steady 故意照抄她的话，交给上层重写；push / pull_back 贴词
        let steady = her.isEmpty ? "刚看到消息" : her
        let w0 = words.first ?? "这事"
        let w1 = words.dropFirst().first ?? "今天"
        let push = intent.contains("REJECT") ? "行，\(w0)的事我不催你" : "\(w1)我留了点时间，带你转一圈"
        let pull = "我这边也在弄\(w0)，先不急着说"

        let out = """
        {"steady":"\(esc(steady))","push":"\(esc(push))","pull_back":"\(esc(pull))"}
        """
        onToken?(out)
        return out
    }

    func unload() {}

    private func esc(_ s: String) -> String {
        s.replacingOccurrences(of: "\"", with: "\\\"")
            .replacingOccurrences(of: "\n", with: " ")
    }

    private func extractTag(_ prompt: String, tag: String) -> String? {
        guard let a = prompt.range(of: "<\(tag)>"),
              let b = prompt.range(of: "</\(tag)>", range: a.upperBound..<prompt.endIndex)
        else { return nil }
        let body = prompt[a.upperBound..<b.lowerBound]
            .trimmingCharacters(in: .whitespacesAndNewlines)
        return body.isEmpty ? nil : body
    }

    private func extractAnchors(_ prompt: String) -> [String] {
        guard let body = extractTag(prompt, tag: "anchor") else { return [] }
        guard let line = body.components(separatedBy: "\n")
            .first(where: { $0.contains("：") }) else { return [] }
        let list = line.components(separatedBy: "：").dropFirst().joined(separator: "：")
        return list.components(separatedBy: " / ")
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
    }

    private func extractLastHer(_ prompt: String) -> String {
        guard let r = prompt.range(of: "<record>") else { return "" }
        let body = prompt[r.upperBound...]
        let lines = body.components(separatedBy: "\n").filter { $0.hasPrefix("她：") }
        return lines.last?.replacingOccurrences(of: "她：", with: "") ?? ""
    }

    private func extractField(_ prompt: String, key: String) -> String {
        guard let r = prompt.range(of: key + "=") else { return "" }
        let rest = prompt[r.upperBound...]
        return String(rest.prefix(while: { !" ，\n<)".contains($0) }))
    }
}
