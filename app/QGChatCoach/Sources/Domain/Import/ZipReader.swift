import Foundation
import Compression

/// 极简 ZIP 读取器：只为「导入聊天截图的压缩包」这一件事。
///
/// 不引第三方依赖，也不做全格式支持：只认 ZIP 的 stored(0) 与 deflate(8) 两种存储方式，
/// 只取图片后缀的条目，其它一律跳过并计数。加密、分卷、zip64 直接判失败，让调用方提示人手解压。
///
/// deflate 流的坑：ZIP 里存的是**裸 deflate**（没有 zlib 头），而 Compression 框架的
/// COMPRESSION_ZLIB 要 zlib 头。所以喂给它之前先补两个字节 `78 9C`，解出来的才是原文。
enum ZipReader {
    struct Entry {
        let name: String
        let data: Data
    }

    enum Failure: Error, CustomStringConvertible {
        case notZip
        case encrypted
        case zip64
        case truncated
        var description: String {
            switch self {
            case .notZip: return "不是有效的 ZIP"
            case .encrypted: return "压缩包加密了，先解开再导入"
            case .zip64: return "不支持 zip64，换普通压缩"
            case .truncated: return "压缩包不完整"
            }
        }
    }

    /// 只解图片条目
    static func readImages(at url: URL) throws -> [Entry] {
        let all = try read(at: url)
        let imageExt: Set<String> = ["png", "jpg", "jpeg", "heic", "webp", "gif"]
        return all.filter { imageExt.contains(($0.name as NSString).pathExtension.lowercased()) }
    }

    static func read(at url: URL) throws -> [Entry] {
        guard let data = try? Data(contentsOf: url) else { throw Failure.truncated }
        return try read(data: data)
    }

    static func read(data: Data) throws -> [Entry] {
        let bytes = [UInt8](data)
        guard bytes.count > 22 else { throw Failure.notZip }
        var out: [Entry] = []
        var i = 0
        while i + 30 <= bytes.count {
            // 本地文件头 0x04034b50
            let sig = u32(bytes, i)
            if sig != 0x04034b50 { break }
            let flags = u16(bytes, i + 6)
            let method = u16(bytes, i + 8)
            let compSize = Int(u32(bytes, i + 18))
            let rawSize = Int(u32(bytes, i + 22))
            let nameLen = Int(u16(bytes, i + 26))
            let extraLen = Int(u16(bytes, i + 28))
            let nameStart = i + 30
            guard nameStart + nameLen + extraLen <= bytes.count else { throw Failure.truncated }
            let name = String(decoding: bytes[nameStart..<(nameStart + nameLen)], as: UTF8.self)
            let dataStart = nameStart + nameLen + extraLen

            if flags & 0x1 != 0 { throw Failure.encrypted }
            if compSize == 0xFFFFFFFF || rawSize == 0xFFFFFFFF { throw Failure.zip64 }

            // 有数据描述符（bit3）时本地头里没有真实大小 —— 这类包我们不碰
            if flags & 0x8 != 0 { break }
            guard dataStart + compSize <= bytes.count else { throw Failure.truncated }
            let payload = Array(bytes[dataStart..<(dataStart + compSize)])

            if !name.hasSuffix("/") {
                switch method {
                case 0:
                    out.append(Entry(name: name, data: Data(payload)))
                case 8:
                    if let inflated = inflateRaw(payload, expected: rawSize) {
                        out.append(Entry(name: name, data: inflated))
                    }
                default:
                    break   // bzip2/lzma 等忽略
                }
            }
            i = dataStart + compSize
        }
        if out.isEmpty { throw Failure.truncated }
        return out
    }

    // MARK: - 小端读数

    private static func u16(_ b: [UInt8], _ o: Int) -> UInt16 {
        guard o + 2 <= b.count else { return 0 }
        return UInt16(b[o]) | (UInt16(b[o + 1]) << 8)
    }

    private static func u32(_ b: [UInt8], _ o: Int) -> UInt32 {
        guard o + 4 <= b.count else { return 0 }
        return UInt32(b[o]) | (UInt32(b[o + 1]) << 8) | (UInt32(b[o + 2]) << 16) | (UInt32(b[o + 3]) << 24)
    }

    /// 裸 deflate → 补 zlib 头 → 用 Compression 解
    private static func inflateRaw(_ payload: [UInt8], expected: Int) -> Data? {
        guard !payload.isEmpty else { return Data() }
        var zlib = [UInt8]([0x78, 0x9C])
        zlib.append(contentsOf: payload)
        let capacity = max(expected, payload.count * 8, 64 * 1024)
        var out = [UInt8](repeating: 0, count: capacity)
        let written = compression_decode_buffer(&out, capacity, zlib, zlib.count, nil, COMPRESSION_ZLIB)
        guard written > 0 else { return nil }
        return Data(out.prefix(written))
    }
}
