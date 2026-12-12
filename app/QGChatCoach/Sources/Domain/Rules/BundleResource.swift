import Foundation

/// Bundle 资源查找：先找根目录，再找 kb/ 子目录，并在多个 bundle 里依次尝试。
///
/// 两个坑一起解决：
/// 1. Xcode 把资源目录当 folder reference 打进去时保留 `kb/` 前缀，当 group 打进去时拍平到根 ——
///    两种配置都合法，代码不该因为工程设置换了就崩。
/// 2. 单测进程里 `Bundle.main` 是 xctest runner，不是 App bundle。只查 main 会让
///    `KnowledgeBase.load()` 在测试里恒为 nil，然后报「知识库资源未打进 bundle」这种误导性错误。
enum BundleResource {
    /// 主 bundle 优先，然后是其它已加载的 bundle（单测时 App 资源在测试 bundle 里）。
    private static func searchBundles() -> [Bundle] {
        var seen = Set<String>()
        var out: [Bundle] = []
        for b in [Bundle.main] + Bundle.allBundles + Bundle.allFrameworks {
            if seen.insert(b.bundleURL.standardizedFileURL.path).inserted {
                out.append(b)
            }
        }
        return out
    }

    static func url(_ name: String, _ ext: String) -> URL? {
        for b in searchBundles() {
            if let u = b.url(forResource: name, withExtension: ext) { return u }
            if let dir = b.resourceURL {
                let nested = dir.appendingPathComponent("kb/\(name).\(ext)")
                if FileManager.default.fileExists(atPath: nested.path) { return nested }
            }
        }
        return nil
    }

    static func data(_ name: String, _ ext: String) -> Data? {
        guard let u = url(name, ext) else { return nil }
        return try? Data(contentsOf: u)
    }

    static func object(_ name: String, _ ext: String) -> [String: Any]? {
        guard let d = data(name, ext),
              let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any]
        else { return nil }
        return o
    }
}
