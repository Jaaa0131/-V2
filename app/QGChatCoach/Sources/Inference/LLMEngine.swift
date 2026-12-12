import Foundation

/// 推理引擎抽象。
///
/// 只有两件事是接口契约：load 一份模型、按 prompt 生成一段文本（可增量）。
/// 上层 GenerationPipeline / PromptAssembler / OutputValidator 不知道背后是 llama.cpp 还是 mock ——
/// 这条边界让 UI 与规则层能在没有模型的情况下完整跑通（CI 与模拟器都靠它）。
///
/// 为什么带 maxTokens / temperature：生成链一开始是一次调用出三档，之后每次重写要换温度
/// （先 0.4 去抄，再 0.85 破局），温度写死在引擎里就没法复现 Python 侧的成绩。
protocol LLMEngine: AnyObject {
    var name: String { get }
    var isLoaded: Bool { get }
    var isMock: Bool { get }
    func load(path: URL?, config: GenerationConfig) throws
    func generate(prompt: String, maxTokens: Int, temperature: Double,
                  onToken: ((String) -> Void)?) async throws -> String
    func unload()
}

extension LLMEngine {
    /// 便捷写法：主生成走配置默认值
    func generate(prompt: String, onToken: ((String) -> Void)? = nil) async throws -> String {
        try await generate(prompt: prompt, maxTokens: 400, temperature: 0.7, onToken: onToken)
    }
}

struct GenerationConfig {
    var temperature: Double = 0.5
    var topP: Double = 0.9
    var topK: Int = 40
    var repeatPenalty: Double = 1.1
    var nCtx: Int = 4096
    /// 输出是固定 JSON（三条回复），正常 200 token 内写完；
    /// 留 400 是因为小模型偶尔会用前言铺垫，硬截断会把 JSON 截成废串。
    var maxTokens: Int = 400
    /// 一次生成最多允许几次推理调用（主生成 + 重写）。Python 侧用同一个预算掐死死循环：
    /// 模型卡在复读时无限重写，比给个兜底句糟得多。
    var repairSends: Int = 6
    var kvQuantized: Bool = true

    /// 实测（scripts/check_budget.py + 20 轮真实对话 case-006）：提示词 1574 字 + 输出 400 = 1974，
    /// 4K 占 48%。够用，且给长对话留了余量。
    static let profileA = GenerationConfig()
    /// 长对话模式：ctx 翻倍，record 可放到 60 轮。8GB 机型才开。
    static let profileB = GenerationConfig(nCtx: 8192)
}
