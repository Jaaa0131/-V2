import Foundation

/// 云端模型配置 —— 走 OpenAI 兼容的 /chat/completions（DeepSeek 默认）。
/// 存 UserDefaults（明文，本机自用；不进任何仓库文件）。
struct RemoteConfig: Codable, Equatable {
    var enabled: Bool = false
    var baseURL: String = "https://api.deepseek.com"
    var apiKey: String = ""
    var model: String = "deepseek-chat"

    var isUsable: Bool {
        enabled
            && !apiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            && URL(string: baseURL.trimmingCharacters(in: .whitespacesAndNewlines)) != nil
    }

    static let defaultsKey = "qg.remote.config"

    static func load() -> RemoteConfig {
        guard let d = UserDefaults.standard.data(forKey: defaultsKey),
              let c = try? JSONDecoder().decode(RemoteConfig.self, from: d) else { return RemoteConfig() }
        return c
    }

    func save() {
        if let d = try? JSONEncoder().encode(self) { UserDefaults.standard.set(d, forKey: Self.defaultsKey) }
    }
}

/// 云端推理引擎：把同一条提示词发给 /chat/completions，拿回文本。
/// 提示词与本地完全同源（PromptAssembler / GenerationPipeline 不感知背后是谁）。
final class RemoteEngine: LLMEngine {
    private let cfg: RemoteConfig
    var name: String { "云端 · \(cfg.model)" }
    var isLoaded: Bool { true }
    var isMock: Bool { false }

    init(cfg: RemoteConfig) { self.cfg = cfg }

    func load(path: URL?, config: GenerationConfig) throws {}
    func unload() {}

    func generate(prompt: String, maxTokens: Int, temperature: Double,
                  onToken: ((String) -> Void)?) async throws -> String {
        let raw = cfg.baseURL.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        guard let url = URL(string: raw + "/chat/completions") else {
            throw NSError(domain: "RemoteEngine", code: 400, userInfo: [NSLocalizedDescriptionKey: "服务地址不合法"])
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 90
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue("Bearer \(cfg.apiKey.trimmingCharacters(in: .whitespacesAndNewlines))", forHTTPHeaderField: "Authorization")
        let body: [String: Any] = [
            "model": cfg.model,
            "messages": [["role": "user", "content": prompt]],
            "temperature": temperature,
            "max_tokens": maxTokens,
            "stream": false,
        ]
        req.httpBody = try JSONSerialization.data(withJSONObject: body)

        let (data, resp) = try await URLSession.shared.data(for: req)
        let http = resp as? HTTPURLResponse
        guard let code = http?.statusCode, code == 200 else {
            let text = String(data: data, encoding: .utf8) ?? ""
            QLog.step("remote http \(http?.statusCode ?? -1) body=\(text.prefix(160))")
            throw NSError(domain: "RemoteEngine", code: http?.statusCode ?? -1,
                          userInfo: [NSLocalizedDescriptionKey: "云端返回 \(http?.statusCode ?? -1)：\(text.prefix(120))"])
        }
        guard let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let choices = obj["choices"] as? [[String: Any]],
              let message = choices.first?["message"] as? [String: Any],
              let text = message["content"] as? String else {
            let text = String(data: data, encoding: .utf8) ?? ""
            QLog.step("remote 解析失败 body=\(text.prefix(160))")
            throw NSError(domain: "RemoteEngine", code: 500, userInfo: [NSLocalizedDescriptionKey: "云端返回格式无法解析"])
        }
        onToken?(text)
        return text
    }
}


