import Foundation

/// 落盘日志：手机上崩了也能知道最后走到哪一步。
///
/// 为什么要它：jetsam 杀进程、Metal 分配失败、llama_decode 里 abort —— 这些都不会弹错误，
/// 只会「闪一下就没了」。App 已经开了 UIFileSharingEnabled，所以
/// `文件 → 我的 iPhone → 聊天教练 → qg.log` 直接能拿到，不用连电脑。
///
/// 规则：只记阶段与关键数值，不记对话正文（那是用户的私事）。
enum QLog {
    private static let lock = NSLock()
    private static let queue = DispatchQueue(label: "qg.log")

    static var fileURL: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        return base.appendingPathComponent("qg.log")
    }

    static func step(_ msg: String) {
        let line = "[\(stamp())] \(msg)\n"
        queue.async {
            lock.lock(); defer { lock.unlock() }
            let url = fileURL
            guard let data = line.data(using: .utf8) else { return }
            if let h = try? FileHandle(forWritingTo: url) {
                defer { try? h.close() }
                _ = try? h.seekToEnd()
                try? h.write(contentsOf: data)
            } else {
                try? data.write(to: url, options: .atomic)
            }
            // 控制台也留一份（模拟器/Console.app 直接看）
            #if DEBUG
            print(line, terminator: "")
            #endif
        }
    }

    /// 未捕获异常（NSException）—— Swift 的 fatalError 走信号，这条兜不住，
    /// 但 Objective-C / 框架层抛的能抓到，值这几行。
    static func installCrashHooks() {
        NSSetUncaughtExceptionHandler { e in
            let syms = e.callStackSymbols.prefix(24).joined(separator: "\n")
            step("UNCAUGHT \(e.name.rawValue): \(e.reason ?? "-")\n\(syms)")
        }
        step("app start \(appVersion()) device=\(deviceModel())")
    }

    static func appVersion() -> String {
        let v = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "?"
        let b = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "?"
        return "\(v)(\(b))"
    }

    static func deviceModel() -> String {
        var info = utsname()
        uname(&info)
        let m = withUnsafeBytes(of: &info.machine) { raw -> String in
            let bytes = raw.prefix(while: { $0 != 0 })
            return String(decoding: bytes, as: UTF8.self)
        }
        return m
    }

    static func memGB() -> String {
        String(format: "%.2f", Double(os_proc_available_memory()) / 1_073_741_824)
    }

    private static func stamp() -> String {
        let f = DateFormatter()
        f.dateFormat = "MM-dd HH:mm:ss.SSS"
        return f.string(from: Date())
    }
}
