import Foundation

// MARK: - 表情包

/// 表情包来源。内置那套随 App 出厂，导入的是大王自己放进去的（相册 / 文件 / ZIP）。
enum StickerSource: String, Codable {
    case builtin
    case imported
}

/// 一个表情包。fileName 指向 Application Support/Stickers 下的图片，不存本体。
/// 分不清情绪的不进候选（unsendableReason 有值即排除），这是候选质量的闸门。
struct Sticker: Codable, Identifiable, Hashable {
    var id: UUID = UUID()
    var name: String
    var fileName: String
    var source: StickerSource = .imported
    /// 情绪标签：开心 / 委屈 / 得意 / 无语 / 想你 …
    var emotions: [String] = []
    /// 意图标签：接话 / 岔开 / 升温 / 收尾 / 认罚
    var intents: [String] = []
    /// 适用阶段，空数组表示不限
    var stages: [String] = []
    /// 非空表示这个包不能用（语义不清、含真人脸、纯文字不好接），原因写在这里
    var unsendableReason: String? = nil
    var addedAt: Date = Date()

    var usable: Bool { unsendableReason == nil && !emotions.isEmpty }

    enum CodingKeys: String, CodingKey {
        case id, name, fileName, source, emotions, intents, stages, unsendableReason, addedAt
    }

    init(name: String, fileName: String, source: StickerSource = .imported,
         emotions: [String] = [], intents: [String] = [], stages: [String] = [],
         unsendableReason: String? = nil) {
        self.name = name
        self.fileName = fileName
        self.source = source
        self.emotions = emotions
        self.intents = intents
        self.stages = stages
        self.unsendableReason = unsendableReason
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decodeIfPresent(UUID.self, forKey: .id) ?? UUID()
        name = try c.decodeIfPresent(String.self, forKey: .name) ?? ""
        fileName = try c.decodeIfPresent(String.self, forKey: .fileName) ?? ""
        source = try c.decodeIfPresent(StickerSource.self, forKey: .source) ?? .imported
        emotions = try c.decodeIfPresent([String].self, forKey: .emotions) ?? []
        intents = try c.decodeIfPresent([String].self, forKey: .intents) ?? []
        stages = try c.decodeIfPresent([String].self, forKey: .stages) ?? []
        unsendableReason = try c.decodeIfPresent(String.self, forKey: .unsendableReason)
        addedAt = try c.decodeIfPresent(Date.self, forKey: .addedAt) ?? Date()
    }
}

// MARK: - 导入任务

enum ImportFormat: String, Codable {
    case images   // 多张截图
    case zip      // 压缩包
    case text     // 一次贴一大段
}

enum ImportState: String, Codable {
    case pending
    case running
    case done
    case failed
}

/// 一次导入。切分、排序、还原气泡都挂在这条记录上，失败可重跑。
struct ImportJob: Codable, Identifiable, Hashable {
    var id: UUID = UUID()
    var girlID: UUID
    var format: ImportFormat
    var state: ImportState = .pending
    var sourceCount: Int = 0        // 几张截图 / 压缩包里几个文件
    var messageCount: Int = 0       // 切出多少条气泡
    var note: String? = nil         // 失败原因或耗时说明
    var createdAt: Date = Date()

    enum CodingKeys: String, CodingKey {
        case id, girlID, format, state, sourceCount, messageCount, note, createdAt
    }

    init(girlID: UUID, format: ImportFormat, sourceCount: Int = 0) {
        self.girlID = girlID
        self.format = format
        self.sourceCount = sourceCount
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decodeIfPresent(UUID.self, forKey: .id) ?? UUID()
        girlID = try c.decode(UUID.self, forKey: .girlID)
        format = try c.decodeIfPresent(ImportFormat.self, forKey: .format) ?? .text
        state = try c.decodeIfPresent(ImportState.self, forKey: .state) ?? .pending
        sourceCount = try c.decodeIfPresent(Int.self, forKey: .sourceCount) ?? 0
        messageCount = try c.decodeIfPresent(Int.self, forKey: .messageCount) ?? 0
        note = try c.decodeIfPresent(String.self, forKey: .note)
        createdAt = try c.decodeIfPresent(Date.self, forKey: .createdAt) ?? Date()
    }
}
