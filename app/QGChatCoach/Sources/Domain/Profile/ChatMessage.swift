import Foundation

// MARK: - 消息：不只有文字

/// 一条消息的类型。表情包与图片要能参与分析，所以不是一个 Bool 能盖住的。
enum MessageKind: String, Codable, CaseIterable {
    case text
    case image
    case sticker
    case screenshot   // 截图导入进来的那一块，原文靠 OCR 还原
}

/// 她说 / 我说。导入聊天记录时由切分器判定。
enum MessageSide: String, Codable {
    case her
    case me
}

/// 一条气泡。assetName 指向 Application Support/Assets 里的文件名，不存图片本体。
struct ChatMessage: Codable, Identifiable, Hashable {
    var id: UUID = UUID()
    var girlID: UUID
    var side: MessageSide
    var kind: MessageKind = .text
    var text: String = ""
    var assetName: String? = nil
    var stickerID: UUID? = nil
    var sentAt: Date = Date()
    /// 这条的语义（表情包：情绪 + 意图；图片：画面描述）。由规则或模型写入。
    var analysis: String? = nil
    /// 导入来源，便于回溯是哪张截图/哪个 ZIP 切出来的
    var importJobID: UUID? = nil
    /// 排序键：导入时可能拿到比 sentAt 更细的原始顺序
    var orderKey: Int = 0

    enum CodingKeys: String, CodingKey {
        case id, girlID, side, kind, text, assetName, stickerID, sentAt, analysis, importJobID, orderKey
    }

    init(girlID: UUID, side: MessageSide, kind: MessageKind = .text, text: String = "",
         assetName: String? = nil, stickerID: UUID? = nil, sentAt: Date = Date(),
         analysis: String? = nil, importJobID: UUID? = nil, orderKey: Int = 0) {
        self.girlID = girlID
        self.side = side
        self.kind = kind
        self.text = text
        self.assetName = assetName
        self.stickerID = stickerID
        self.sentAt = sentAt
        self.analysis = analysis
        self.importJobID = importJobID
        self.orderKey = orderKey
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decodeIfPresent(UUID.self, forKey: .id) ?? UUID()
        girlID = try c.decode(UUID.self, forKey: .girlID)
        side = try c.decodeIfPresent(MessageSide.self, forKey: .side) ?? .her
        kind = try c.decodeIfPresent(MessageKind.self, forKey: .kind) ?? .text
        text = try c.decodeIfPresent(String.self, forKey: .text) ?? ""
        assetName = try c.decodeIfPresent(String.self, forKey: .assetName)
        stickerID = try c.decodeIfPresent(UUID.self, forKey: .stickerID)
        sentAt = try c.decodeIfPresent(Date.self, forKey: .sentAt) ?? Date()
        analysis = try c.decodeIfPresent(String.self, forKey: .analysis)
        importJobID = try c.decodeIfPresent(UUID.self, forKey: .importJobID)
        orderKey = try c.decodeIfPresent(Int.self, forKey: .orderKey) ?? 0
    }
}

// MARK: - 候选回复

/// 三条候选（稳 / 进 / 退）。改过字的要留原句，方便回看模型原本给了什么。
struct ReplyCandidate: Codable, Identifiable, Hashable {
    var id: UUID = UUID()
    var tone: String            // 稳 / 进 / 退
    var text: String
    var originalText: String
    var stickerID: UUID? = nil  // 建议配的表情包
    var createdAt: Date = Date()

    var isEdited: Bool { text != originalText }

    enum CodingKeys: String, CodingKey { case id, tone, text, originalText, stickerID, createdAt }

    init(tone: String, text: String, stickerID: UUID? = nil) {
        self.tone = tone
        self.text = text
        self.originalText = text
        self.stickerID = stickerID
    }
}
