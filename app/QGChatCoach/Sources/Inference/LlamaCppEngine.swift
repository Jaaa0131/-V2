//  llama.cpp 桥接：手机本地跑 Qwen2.5-3B-Instruct Q4_K_M。
//
//  与 Python 侧 (scripts/run_local_eval.py) 对齐的三件事，缺一条就出不了三条回复：
//   1. 单条 user 消息 —— 整段提示词（含 SYSTEM）原样塞进一个 user turn，不拆 system/user；
//   2. 格式由解码器锁死 —— 这台 3B 会照抄示例，所以用 GBNF 语法强出
//      {"steady":"…","push":"…","pull_back":"…"}，提示词只负责内容；
//   3. 关思考 —— Qwen3 默认先吐 一段 再答，那段落不进 JSON，模板尾部追加 /no_think。
//
//  未链接 llama.xcframework 时（本机 Windows、纯 Swift 单测）走 #else 分支的 stub，
//  调用即抛 .unavailable，不影响编译与其余测试。

#if canImport(llama)
import llama
#endif
import Foundation

enum LlamaCppError: LocalizedError {
    case unavailable
    case modelLoad(String)
    case contextCreate
    case tokenize
    case decode(Int32)
    case contextOverflow(Int, Int)
    case empty

    var errorDescription: String? {
        switch self {
        case .unavailable: return "本地推理未接入（llama.xcframework 未链接）"
        case .modelLoad(let p): return "模型加载失败：\(p)"
        case .contextCreate: return "上下文创建失败（内存不足？）"
        case .tokenize: return "分词失败"
        case .decode(let code): return "解码失败（llama_decode=\(code)）"
        case .contextOverflow(let need, let cap): return "输入过长：\(need) tokens > \(cap)"
        case .empty: return "模型没吐出内容"
        }
    }
}

#if canImport(llama)

/// 一条 llama_context 只服务一个线程；对外用串行队列，async 包装。
final class LlamaCppEngine: LLMEngine, @unchecked Sendable {
    let name = "llama.cpp · 本地模型"
    private(set) var isLoaded = false
    let isMock = false

    private let nCtx: UInt32
    /// n_batch 与「喂提示词」的步长必须一致：按 128 分块喂，就不该让 llama 一次算 512。
    /// 512 会在 8GB 机上把计算缓冲顶到几百 MB，是 2026-12-13 那次真机闪退的嫌疑之一。
    private let nBatch: Int32 = 128
    private let queue = DispatchQueue(label: "qg.llama.engine")
    private var model: OpaquePointer?
    private var ctx: OpaquePointer?
    private var vocab: OpaquePointer?
    private var modelPath: String?
    private var config = GenerationConfig()
    /// Qwen3 系才认 `/no_think`（关思考链）。对 Qwen2.5 它是普通正文，会污染输入。
    private var thinkingModel = false

    init(nCtx: UInt32 = 8192) {
        self.nCtx = nCtx
    }

    deinit { unload() }

    // MARK: - 生命周期

    func load(path: URL?, config: GenerationConfig) throws {
        guard let url = path else { throw LlamaCppError.modelLoad("路径为空") }
        self.config = config
        unload()
        let lowered = url.lastPathComponent.lowercased()
        thinkingModel = lowered.contains("qwen3") || lowered.contains("qwen-3")

        var mparams = llama_model_default_params()
        mparams.n_gpu_layers = config.nGpuLayers   // 默认 0：纯 CPU，峰值内存最低
        // 不要设 use_mmap / use_mlock：llama.cpp 新版把这两个字段换成了 load_mode 枚举，
        // 写了就编译不过（本地 llama.h 已核实无 use_mmap）。默认本来就是 mmap 加载。

        QLog.step("llama 加载模型 gpu_layers=\(config.nGpuLayers) ctx=\(nCtx) 余量=\(QLog.memGB())GB")
        guard let m = llama_model_load_from_file(url.path, mparams) else {
            QLog.step("llama 模型加载失败 \(url.lastPathComponent)")
            throw LlamaCppError.modelLoad(url.lastPathComponent)
        }
        QLog.step("llama 模型就绪 余量=\(QLog.memGB())GB")

        var cparams = llama_context_default_params()
        cparams.n_ctx = nCtx
        cparams.n_batch = UInt32(nBatch)
        cparams.n_ubatch = UInt32(nBatch)
        cparams.n_seq_max = 1

        guard let c = llama_init_from_model(m, cparams) else {
            llama_model_free(m)
            QLog.step("llama 上下文创建失败（内存不足）")
            throw LlamaCppError.contextCreate
        }
        QLog.step("llama 上下文就绪 余量=\(QLog.memGB())GB")

        model = m
        ctx = c
        vocab = llama_model_get_vocab(m)
        modelPath = url.path
        isLoaded = true
    }

    func unload() {
        queue.sync {
            if let c = ctx { llama_free(c) }
            if let m = model { llama_model_free(m) }
            ctx = nil
            model = nil
            vocab = nil
            isLoaded = false
        }
    }

    // MARK: - 生成

    func generate(prompt: String, maxTokens: Int,
                  temperature: Double,
                  onToken: ((String) -> Void)?) async throws -> String {
        try await withCheckedThrowingContinuation { (cont: CheckedContinuation<String, Error>) in
            queue.async {
                do {
                    let out = try self.run(prompt: prompt, maxTokens: maxTokens,
                                           temperature: temperature, onToken: onToken)
                    cont.resume(returning: out)
                } catch {
                    cont.resume(throwing: error)
                }
            }
        }
    }

    private func run(prompt: String, maxTokens: Int, temperature: Double,
                     onToken: ((String) -> Void)?) throws -> String {
        guard isLoaded, let ctx, let vocab else { throw LlamaCppError.unavailable }

        // 1. ChatML 单 user turn —— llama-server 对 messages=[user] 用的就是这段。
        //    `/no_think` 只给 Qwen3（它的开关）；喂给 Qwen2.5 会被当成正文的一部分。
        let guardFlag = thinkingModel ? "\n/no_think" : ""
        let text = "<|im_start|>user\n" + prompt + guardFlag + "\n<|im_end|>\n<|im_start|>assistant\n"
        var tokens = [llama_token](repeating: 0, count: text.utf8.count + 32)
        let n = text.withCString { ptr -> Int32 in
            llama_tokenize(vocab, ptr, Int32(text.utf8.count),
                           &tokens, Int32(tokens.count), false, true)
        }
        guard n > 0 else { throw LlamaCppError.tokenize }
        let promptTokens = Array(tokens.prefix(Int(n)))
        guard promptTokens.count + maxTokens <= Int(nCtx) else {
            throw LlamaCppError.contextOverflow(promptTokens.count + maxTokens, Int(nCtx))
        }

        // 2. 提示词分块喂进去（n_batch=128），位置从 0 连续
        QLog.step("llama 提示词 \(promptTokens.count) tokens / ctx \(nCtx)")
        var decoded: Int32 = 0
        for chunk in stride(from: 0, to: promptTokens.count, by: Int(nBatch)).map({
            Array(promptTokens[$0..<min($0 + Int(nBatch), promptTokens.count)])
        }) {
            let rc = decode(chunk, startPos: decoded)
            guard rc == 0 else {
                QLog.step("llama 预填失败 rc=\(rc)")
                throw LlamaCppError.decode(rc)
            }
            decoded += Int32(chunk.count)
        }
        guard decoded > 0 else { throw LlamaCppError.decode(-1) }

        // 3. 采样链：语法锁格式 → 温度/截断 → 抽签
        let sparams = llama_sampler_chain_default_params()
        guard let chain = llama_sampler_chain_init(sparams) else {
            throw LlamaCppError.contextCreate
        }
        defer { llama_sampler_free(chain) }

        // 语法必须跟这一轮要的结构一致：主生成要三档，重写只要 {"reply"}。
        // 锁错就会互相打架（Python 侧 2026-12-12 就是这么废掉 119 次重写的：
        // 提示词要单键、解码器逼三键，输出变成 `她委屈哭了呢。'}ofirefoxuserchema={`)。
        // 判据就是提示词里的 JSON 契约本身，比传一个额外开关更不容易接错。
        let grammar: String
        if prompt.contains(#"{"reply""#) {
            grammar = Self.replyGrammar
        } else if prompt.contains(#""mood""#) {
            grammar = Self.momentsGrammar
        } else {
            grammar = Self.jsonGrammar
        }
        grammar.withCString { g in
            llama_sampler_chain_add(chain, llama_sampler_init_grammar(vocab, g, "root"))
        }
        llama_sampler_chain_add(chain, llama_sampler_init_top_k(40))
        llama_sampler_chain_add(chain, llama_sampler_init_top_p(0.95, 1))
        llama_sampler_chain_add(chain, llama_sampler_init_temp(Float(max(0.01, temperature))))
        llama_sampler_chain_add(chain, llama_sampler_init_dist(UInt32.random(in: 0..<UInt32.max)))

        // 4. 逐 token 解码，遇 EOG / 结构闭合 / 满额停
        //
        // 2026-12-13 真机崩溃报告（QGChatCoach-2026-12-13-144526.ips）：
        //   qg.llama.engine → llama_sampler_chain_accept → llama_grammar_accept_token → C++ throw
        //   → ggml_uncaught_exception → abort()
        // 两点教训，都在这段里改掉了：
        //   a. 新版 llama.cpp 的 llama_sampler_sample() **内部已经 accept**，再手动 accept 一次
        //      等于让语法走两步，栈提前掏空，下一次 accept 直接抛异常把进程打死（跨 FFI 的 C++ 异常抓不住）。
        //   b. 语法匹配完 root（`}`）之后只允许 EOG，而 Qwen 的收尾 token 是 `<|im_end|>` 不是 EOG，
        //      再采样就是在赌 —— 所以自己数括号，闭合就停，不等 EOG。
        let started = Date()
        var produced: [llama_token] = []
        var piece = [CChar](repeating: 0, count: 512)
        var depth = 0
        var inString = false
        var escaped = false
        var closed = false
        for step in 0..<maxTokens {
            let tok = llama_sampler_sample(chain, ctx, -1)   // 内部已 accept，不要再调 accept
            if llama_vocab_is_eog(vocab, tok) { break }
            produced.append(tok)

            let pn = llama_token_to_piece(vocab, tok, &piece, Int32(piece.count), 0, true)
            if pn > 0 {
                let s = String(decoding: piece.prefix(Int(pn)).map { UInt8(bitPattern: $0) }, as: UTF8.self)
                // 模型把 chat 模板的收尾符当正文吐出来 —— 到此为止，别让 `<|im_end|>` 进 JSON
                if s.contains("<|im_end|>") || s.contains("<|endoftext|>") { break }
                onToken?(s)
                for ch in s {
                    if inString {
                        if escaped { escaped = false }
                        else if ch == "\\" { escaped = true }
                        else if ch == "\"" { inString = false }
                    } else if ch == "\"" {
                        inString = true
                    } else if ch == "{" {
                        depth += 1
                    } else if ch == "}" {
                        depth -= 1
                        if depth == 0 { closed = true }
                    }
                }
            }

            let rc = decode([tok], startPos: decoded + Int32(step))
            guard rc == 0 else {
                QLog.step("llama 解码失败 step=\(step) rc=\(rc) 余量=\(QLog.memGB())GB")
                throw LlamaCppError.decode(rc)
            }
            if closed { break }
        }
        let secs = Date().timeIntervalSince(started)
        let rate = secs > 0 ? Double(produced.count) / secs : 0
        QLog.step("llama 生成 \(produced.count) tokens \(String(format: "%.1f", rate)) tok/s 余量=\(QLog.memGB())GB")

        guard !produced.isEmpty else { throw LlamaCppError.empty }

        // 5. 一次性 detokenize（逐 token 拼会切开多字节汉字）
        var out = [UInt8]()
        for tok in produced {
            let pn = llama_token_to_piece(vocab, tok, &piece, Int32(piece.count), 0, true)
            if pn > 0 { out.append(contentsOf: piece.prefix(Int(pn)).map { UInt8(bitPattern: $0) }) }
        }
        return String(decoding: out, as: UTF8.self)
    }

    /// 把一批 token 从 startPos 开始喂进 KV，返回 llama_decode 的返回码。
    private func decode(_ tokens: [llama_token], startPos: Int32) -> Int32 {
        guard let ctx, !tokens.isEmpty else { return -1 }
        let cap = Int32(tokens.count)
        var batch = llama_batch_init(cap, 0, 1)
        defer { llama_batch_free(batch) }
        batch.n_tokens = cap
        for i in 0..<Int(cap) {
            batch.token?[i] = tokens[i]
            batch.pos?[i] = startPos + Int32(i)
            batch.n_seq_id?[i] = 1
            batch.seq_id?[i]?[0] = 0
            batch.logits?[i] = (i == Int(cap) - 1) ? 1 : 0
        }
        return llama_decode(ctx, batch)
    }

    /// 只认三个键、固定顺序、值必须是字符串 —— 与 run_local_eval.py 的 json_schema 等价。
    private static let jsonGrammar = #"""
    root ::= "{" ws dq "steady" dq ws ":" ws str ws "," ws dq "push" dq ws ":" ws str ws "," ws dq "pull_back" dq ws ":" ws str ws "}"
    ws ::= [ \t\n]*
    dq ::= "\""
    str ::= "\"" char* "\""
    char ::= [^"\\\x00-\x1F\x7F] | "\\" (["\\/bfnrt] | "u" [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F])
    """#

    /// 朋友圈分析：{"mood","topics":[],"avoid":[],"advice"} —— 提示词里出现 "mood" 键时用它。
    private static let momentsGrammar = #"""
    root ::= "{" ws dq "mood" dq ws ":" ws str ws "," ws dq "topics" dq ws ":" ws list ws "," ws dq "avoid" dq ws ":" ws list ws "," ws dq "advice" dq ws ":" ws str ws "}"
    list ::= "[" ws "]" | "[" ws str (ws "," ws str)* ws "]"
    ws ::= [ \t\n]*
    dq ::= "\""
    str ::= "\"" char* "\""
    char ::= [^"\\\x00-\x1F\x7F] | "\\" (["\\/bfnrt] | "u" [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F])
    """#

    /// 重写只要一句话：{"reply": "那句话"} —— 对应 REPAIR_SYSTEM 的单键契约。
    private static let replyGrammar = #"""
    root ::= "{" ws dq "reply" dq ws ":" ws str ws "}"
    ws ::= [ \t\n]*
    dq ::= "\""
    str ::= "\"" char* "\""
    char ::= [^"\\\x00-\x1F\x7F] | "\\" (["\\/bfnrt] | "u" [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F])
    """#
}

#else

/// 没链接 llama.xcframework 时的占位：接口齐、调用即刻报错，保证 App 与单测照样编译。
final class LlamaCppEngine: LLMEngine {
    let name = "llama.cpp · 未链接"
    private(set) var isLoaded = false
    let isMock = false
    private let reason: String

    init(nCtx: UInt32 = 8192) {
        reason = "构建时未链接 llama.xcframework（需 macOS 侧 build-xcframework.sh 产出）"
    }

    func load(path: URL?, config: GenerationConfig) throws {
        throw LlamaCppError.modelLoad(reason)
    }

    func generate(prompt: String, maxTokens: Int,
                  temperature: Double,
                  onToken: ((String) -> Void)?) async throws -> String {
        throw LlamaCppError.unavailable
    }

    func unload() {}
}

#endif
