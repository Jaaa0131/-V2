import Foundation

/// 模型管理器 —— 负责「能不能加载、加载哪一档、什么条件下卸掉」。
///
/// 三条红线（spec §6.3，jetsam 会直接杀进程）：
///   1. 启动先看 os_proc_available_memory，低于 模型体积×1.35 就降到下一档；
///   2. 进后台立即 unload，回前台重载（mmap 重载 0.3–1s，可接受）；
///   3. 热状态 .serious 降档、.critical 只给规则输出。
///
/// 模型文件不进 bundle：导入式落在 Application Support/Models/，必须
/// isExcludedFromBackup = true，否则 iCloud 会试图上传 2.5GB。
@MainActor
final class ModelManager: ObservableObject {
    struct ModelFile: Identifiable, Hashable {
        let id: String          // 文件名
        let url: URL
        let bytes: Int64
        var sizeGB: Double { Double(bytes) / 1_073_741_824 }
    }

    @Published private(set) var installed: [ModelFile] = []
    @Published private(set) var active: ModelFile?
    @Published private(set) var engineStatus: String = "未加载"
    @Published var longContextMode = false

    private var engine: LLMEngine = MockEngine()

    var current: LLMEngine { engine }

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
    }

    /// 可用内存判断：拿不到数字就当不足（保守）
    func availableMemoryGB() -> Double {
        Double(os_proc_available_memory()) / 1_073_741_824
    }

    func load(_ file: ModelFile) {
        let need = file.sizeGB * 1.35
        let have = availableMemoryGB()
        guard have >= need else {
            engineStatus = "内存不足：需 \(String(format: "%.1f", need))GB，可用 \(String(format: "%.1f", have))GB"
            return
        }
        guard let real = makeEngine(path: file.url) else {
            engineStatus = "引擎未接入（llama.cpp 待编译）"
            return
        }
        do {
            try real.load(path: file.url, config: longContextMode ? .profileB : .profileA)
            engine = real
            active = file
            engineStatus = "已加载 \(file.id)"
        } catch {
            engineStatus = "加载失败：\(error.localizedDescription)"
        }
    }

    /// llama.cpp 桥接层未接入前返回 nil，UI 显示「引擎未接入」而不是假装加载成功。
    /// 装上模型文件就接 llama.cpp；没链接 xcframework 时它会自己降级成 stub，
    /// load() 抛错由上层显示在 engineStatus 里，不会假装能跑。
    func makeEngine(path: URL) -> LLMEngine? {
        guard FileManager.default.fileExists(atPath: path.path) else { return nil }
        return LlamaCppEngine(nCtx: longContextMode ? 8192 : 4096)
    }

    func unload() {
        engine.unload()
        active = nil
        engine = MockEngine()
        engineStatus = "已卸载（后台释放内存）"
    }
}
