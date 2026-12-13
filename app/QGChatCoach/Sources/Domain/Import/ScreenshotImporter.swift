import Foundation
import Vision
import UIKit

/// 截图 → 文本行（带位置）。只做 OCR，不做语义。
/// 微信截图的判定全靠位置：左半边是她的气泡，右半边是「我」的绿气泡。
struct OCRLine {
    let text: String
    /// 归一化坐标，左上角原点（Vision 给的是左下角，这里已经翻好）
    let box: CGRect
}

enum ScreenshotOCR {
    enum Failure: Error, CustomStringConvertible {
        case noText
        case badImage
        var description: String {
            switch self {
            case .noText: return "这张截图没认出字"
            case .badImage: return "图片读不出来"
            }
        }
    }

    static func lines(in image: UIImage) async throws -> [OCRLine] {
        guard let cg = image.cgImage else { throw Failure.badImage }
        return try await withCheckedThrowingContinuation { cont in
            let request = VNRecognizeTextRequest { req, err in
                if let err {
                    cont.resume(throwing: err)
                    return
                }
                let obs = (req.results as? [VNRecognizedTextObservation]) ?? []
                let lines: [OCRLine] = obs.compactMap { o in
                    guard let top = o.topCandidates(1).first else { return nil }
                    let b = o.boundingBox      // origin 左下
                    let flipped = CGRect(x: b.minX, y: 1 - b.maxY, width: b.width, height: b.height)
                    return OCRLine(text: top.string, box: flipped)
                }
                if lines.isEmpty {
                    cont.resume(throwing: Failure.noText)
                } else {
                    cont.resume(returning: lines)
                }
            }
            request.recognitionLanguages = ["zh-Hans", "en-US"]
            request.recognitionLevel = .accurate
            request.usesLanguageCorrection = true

            let handler = VNImageRequestHandler(cgImage: cg, options: [:])
            do {
                try handler.perform([request])
            } catch {
                cont.resume(throwing: error)
            }
        }
    }
}

/// 一张截图解析出来的东西
struct ParsedScreenshot: Identifiable {
    let id = UUID()
    let name: String
    /// 截图里出现的第一个时间戳（用于跨截图排序）；没有就是 nil
    let stamp: Date?
    let messages: [ChatMessage]
}

/// 多张截图 / 一个 ZIP → 一串有序消息。
///
/// 排序规矩（大王 2026-12-13 定）：
/// 1. 能读到时间戳的，按时间戳；
/// 2. 读不到时间戳的，按文件名自然序（截图 1、截图 2、截图 10 要按数字排，不能按字符串）；
/// 3. 同一张图内部，按气泡纵向位置从上到下。
enum ScreenshotImporter {
    /// 时间戳正则：16:28 / 今天 16:28 / 昨天 10:30 / 星期四 11:31 / 2026年12月13日 16:28
    private static let timeOnly = try! NSRegularExpression(pattern: #"^(\d{1,2}):(\d{2})$"#)
    private static let timeWithDay = try! NSRegularExpression(pattern: #"(\d{1,2}):(\d{2})"#)

    static func parse(name: String, image: UIImage, girlID: UUID) async throws -> ParsedScreenshot {
        let lines = try await ScreenshotOCR.lines(in: image)
        let sorted = lines.sorted { $0.box.minY < $1.box.minY }

        var stamp: Date? = nil
        var out: [ChatMessage] = []
        var order = 0
        for line in sorted {
            let t = line.text.trimmingCharacters(in: .whitespacesAndNewlines)
            if t.isEmpty { continue }
            if stamp == nil, let d = parseStamp(t) { stamp = d; continue }
            // 纯时间戳行（居中、窄）跳过，别当成气泡
            if isJustStamp(t) { continue }
            if t.count <= 1, t.rangeOfCharacter(from: .letters) == nil { continue }

            let side: MessageSide = line.box.midX > 0.5 ? .me : .her
            out.append(ChatMessage(girlID: girlID, side: side, kind: .text, text: t,
                                   sentAt: stamp ?? Date(), importJobID: nil, orderKey: order))
            order += 1
        }
        guard !out.isEmpty else { throw ScreenshotOCR.Failure.noText }
        return ParsedScreenshot(name: name, stamp: stamp, messages: out)
    }

    /// 跨截图排序：有时间戳按时间；没有就按文件名里的数字（自然序）
    static func order(_ list: [ParsedScreenshot]) -> [ParsedScreenshot] {
        list.enumerated().sorted { a, b in
            let x = a.element, y = b.element
            switch (x.stamp, y.stamp) {
            case let (lx?, ly?): return lx == ly ? naturalLess(x.name, y.name) : lx < ly
            case (_?, nil): return true
            case (nil, _?): return false
            case (nil, nil): return naturalLess(x.name, y.name)
            }
        }.map(\.element)
    }

    static func naturalLess(_ a: String, _ b: String) -> Bool {
        let na = numbers(in: a), nb = numbers(in: b)
        for i in 0..<min(na.count, nb.count) where na[i] != nb[i] { return na[i] < nb[i] }
        if na.count != nb.count { return na.count < nb.count }
        return a.localizedStandardCompare(b) == .orderedAscending
    }

    private static func numbers(in s: String) -> [Int] {
        s.split(whereSeparator: { !$0.isNumber }).compactMap { Int($0) }
    }

    private static func isJustStamp(_ s: String) -> Bool {
        let range = NSRange(s.startIndex..., in: s)
        return timeOnly.firstMatch(in: s, range: range) != nil
    }

    private static func parseStamp(_ s: String) -> Date? {
        let range = NSRange(s.startIndex..., in: s)
        guard let m = timeWithDay.firstMatch(in: s, range: range),
              let hRange = Range(m.range(at: 1), in: s),
              let mRange = Range(m.range(at: 2), in: s),
              let h = Int(s[hRange]), let mi = Int(s[mRange]), h < 24, mi < 60
        else { return nil }
        // 只有「今天 HH:mm」「昨天 HH:mm」这种带日期语义的行才当作截图时间
        guard s.contains("今天") || s.contains("昨天") || s.contains("星期") || s.contains("月") else { return nil }
        var comps = Calendar.current.dateComponents([.year, .month, .day], from: Date())
        if s.contains("昨天"), let d = Calendar.current.date(byAdding: .day, value: -1, to: Date()) {
            comps = Calendar.current.dateComponents([.year, .month, .day], from: d)
        }
        comps.hour = h
        comps.minute = mi
        return Calendar.current.date(from: comps)
    }
}
