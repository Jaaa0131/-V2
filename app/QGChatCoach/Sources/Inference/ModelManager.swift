import Foundation

/// 模型管理器 —— 负责「能不能加载、加载哪一档、什么条件下卸掉」。
///
/// 三条红线（spec §6.3，jetsam 会直接杀进程）：
///   1. 启动先看 os_proc_available_memory，低于 模型体积×1.35 就降档；
///   2. 进后台立即 unload，回前台重载（mmap 重载 0.3–1s，可接受）；
///   3. 热状态 .serious 降档、.critical 只给规则输出。
///
/// 2026-12-13 真机教训：`load()` 原来在 MainActor 上同步跑 llama，UI 冻住、状态不刷新，
/// 用户看到的是「点加载没反应」。改成后台线程加载 + 阶段状态（检查内存 → 加载中 → 已加载/失败），
/// 每一步写进 qg.log。
@MainActor
final class ModelManager: ObservableObject {
    struct ModelFile: Identifiable, Hashable {
        let id: String
        let url: URL
        let bytes: Int64
        var sizeGB: Double { Double(bytes) / 1_073_741_824 }
    }

    @Published private(set) var installed: [ModelFile] = []
    @Published private(set) var active: ModelFile?
    @Published private(set) var engineStatus: String = "未加载"
    @Published private(set) var isLoading = false
    @Published var longContextMode = false

    private var engine: LLMEngine = MockEngine()
    /// 上次成功加载的模型 —— 回前台自动重载，不再掉回占位引擎
    private var lastLoadedURL: URL?

    /// 云端（OpenAI 兼容）配置；启用后直接取代本地引擎。
    @Published var remote: RemoteConfig = RemoteConfig.load()

    var current: LLMEngine { engine }
    var isRemoteActive: Bool { engine is RemoteEngine }

    init() {
        if remote.isUsable {
            let e = RemoteEngine(cfg: remote)
            engine = e
            engineStatus = "云端已启用 \(remote.model)"
        }
    }

    /// 保存并立即切换云端/本地。
    func applyRemote(_ cfg: RemoteConfig) {
        remote = cfg
        cfg.save()
        if cfg.isUsable {
            engine = RemoteEngine(cfg: cfg)
            active = nil
            engineStatus = "云端已启用 \(cfg.model)"
            QLog.step("remote 启用 \(cfg.baseURL) \(cfg.model)")
        } else if engine is RemoteEngine {
            engine = MockEngine()
            engineStatus = "未加载"
            QLog.step("remote 关闭")
        }
    }

    /// 进前台 / 生成前调用：没有真引擎就把上次那个模型重新装回来。
    /// 2026-12-14 真机教训：去微信复制一条再回来，进后台已卸模型，
    /// 回来只 refresh 不重载 → engine 掉回 MockEngine → 三条回复全是占位模板句。
    @discardableResult
    func reloadIfNeeded() async -> Bool {
        if !engine.isMock && engine.isLoaded { return true }
        guard let url = lastLoadedURL ?? installed.first?.url,
              let f = installed.first(where: { $0.url == url }) else {
            QLog.step("reload 跳过：没有可用模型")
            return false
        }
        QLog.step("reload 开始 \(f.id)")
        await load(f)
        return !engine.isMock
    }

    private var modelsDir: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return base.appendingPathComponent("Models", isDirectory: true)
    }

    func refresh() {
        try? FileManager.default.createDirectory(at: modelsDir, withIntermediateDirectories: true)
        let urls = (try? FileManager.default.contentsOfDirectory(
            at: modelsDir, includingPropertiesForKeys: [.fileSizeKey])) ?? []
        installed = urls.filter { $0.pathExtension == "gguf" }.compactMap { u in
            let size = (try? u.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? 0
            return ModelFile(id: u.lastPathComponent, url: u, bytes: Int64(size))
        }.sorted { $0.bytes > $1.bytes }
        QLog.step("refresh models=\(installed.map(\.id)) status=\(engineStatus)")
    }

    func availableMemoryGB() -> Double {
        Double(os_proc_available_memory()) / 1_073_741_824
    }

    /// 后台加载。UI 全程可动，失败原因写进 engineStatus（不再静默）。
    func load(_ file: ModelFile) async {
        guard !isLoading else { return }
        if remote.isUsable {
            engineStatus = "云端已启用（要跑本地先在设置里关掉云端）"
            QLog.step("load 跳过：云端已启用")
            return
        }
        let need = file.sizeGB * 1.45        // 1.35 是权重+KV，1.45 再留计算缓冲余量
        let have = availableMemoryGB()
        QLog.step("load 请求 \(file.id) size=\(String(format: "%.2f", file.sizeGB))GB need=\(String(format: "%.2f", need))GB have=\(String(format: "%.2f", have))GB")
        guard have >= need else {
            engineStatus = "内存不足：需 \(String(format: "%.1f", need))GB，可用 \(String(format: "%.1f", have))GB"
            QLog.step("load 拒绝：内存不足")
            return
        }
        guard let real = makeEngine(path: file.url) else {
            engineStatus = "引擎未接入（llama.cpp 待编译）"
            QLog.step("load 拒绝：引擎未链接")
            return
        }

        isLoading = true
        engineStatus = "加载中…"
        defer { isLoading = false }

        let config = longContextMode ? GenerationConfig.profileB : .profileA
        do {
            try await withCheckedThrowingContinuation { (cont: CheckedContinuation<Void, Error>) in
                DispatchQueue.global(qos: .userInitiated).async {
                    do {
                        try real.load(path: file.url, config: config)
                        cont.resume()
                    } catch {
                        cont.resume(throwing: error)
                    }
                }
            }
            engine = real
            active = file
            lastLoadedURL = file.url
            engineStatus = "已加载 \(file.id)"
            QLog.step("load 成功 ctx=\(config.nCtx) gpu=\(config.nGpuLayers) 余量=\(QLog.memGB())GB")

            // 加载完再看一眼：低于 300MB 说明下一步生成必死，主动放掉比被 jetsam 杀体面
            if availableMemoryGB() < 0.3 {
                QLog.step("load 后余量告急，主动卸载")
                unload()
                engineStatus = "加载成功但内存余量不足，已卸载（关掉后台 App 再试）"
            }
        } catch {
            engineStatus = "加载失败：\(error.localizedDescription)"
            QLog.step("load 失败：\(error)")
        }
    }

    func makeEngine(path: URL) -> LLMEngine? {
        guard FileManager.default.fileExists(atPath: path.path) else {
            QLog.step("makeEngine 找不到文件 \(path.lastPathComponent)")
            return nil
        }
        return LlamaCppEngine(nCtx: UInt32(longContextMode ? GenerationConfig.profileB.nCtx
                                                         : GenerationConfig.profileA.nCtx))
    }

    func unload() {
        if engine is RemoteEngine {
            QLog.step("unload 跳过：云端引擎无需卸载")
            return
        }
        engine.unload()
        active = nil
        engine = MockEngine()
        engineStatus = "已卸载（后台释放内存）"
        QLog.step("unload 完成 余量=\(QLog.memGB())GB")
    }
}
