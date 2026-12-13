import Foundation

// MARK: - 全量快照

/// 一次写盘的完整内容。只有一个文件，规模在千条消息内够用；
/// 真的撑不住时再按 girlID 拆文件，别提前拆。
struct ProfileSnapshot: Codable {
    var girls: [GirlProfile] = []
    var stickers: [Sticker] = []
    var messages: [ChatMessage] = []
    var candidates: [String: [ReplyCandidate]] = [:]   // key = her 消息 id 的 uuidString
    var importJobs: [ImportJob] = []
    var settings: AppSettings = AppSettings()
    var schemaVersion: Int = 1

    enum CodingKeys: String, CodingKey {
        case girls, stickers, messages, candidates, importJobs, settings, schemaVersion
    }

    init() {}

    init(girls: [GirlProfile], stickers: [Sticker], messages: [ChatMessage],
         candidates: [String: [ReplyCandidate]], importJobs: [ImportJob], settings: AppSettings) {
        self.girls = girls
        self.stickers = stickers
        self.messages = messages
        self.candidates = candidates
        self.importJobs = importJobs
        self.settings = settings
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        girls = try c.decodeIfPresent([GirlProfile].self, forKey: .girls) ?? []
        stickers = try c.decodeIfPresent([Sticker].self, forKey: .stickers) ?? []
        messages = try c.decodeIfPresent([ChatMessage].self, forKey: .messages) ?? []
        candidates = try c.decodeIfPresent([String: [ReplyCandidate]].self, forKey: .candidates) ?? [:]
        importJobs = try c.decodeIfPresent([ImportJob].self, forKey: .importJobs) ?? []
        settings = try c.decodeIfPresent(AppSettings.self, forKey: .settings) ?? AppSettings()
        schemaVersion = try c.decodeIfPresent(Int.self, forKey: .schemaVersion) ?? 1
    }
}

/// 界面偏好。放这里而不是 UserDefaults，导出一份就全带走了。
struct AppSettings: Codable, Hashable {
    var defaultType: GirlType? = nil
    var defaultWant: WantHorizon = .undecided
    var longContext: Bool = false
    var candidateCount: Int = 3
    var allowStickerPick: Bool = true

    enum CodingKeys: String, CodingKey {
        case defaultType, defaultWant, longContext, candidateCount, allowStickerPick
    }

    init() {}

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        defaultType = try c.decodeIfPresent(GirlType.self, forKey: .defaultType)
        defaultWant = try c.decodeIfPresent(WantHorizon.self, forKey: .defaultWant) ?? .undecided
        longContext = try c.decodeIfPresent(Bool.self, forKey: .longContext) ?? false
        candidateCount = try c.decodeIfPresent(Int.self, forKey: .candidateCount) ?? 3
        allowStickerPick = try c.decodeIfPresent(Bool.self, forKey: .allowStickerPick) ?? true
    }
}

// MARK: - 仓库

/// 档案仓库：读一次全量进内存，改完写盘。写盘失败只记日志，不抛给界面。
final class ProfileStore: ObservableObject {
    static let shared = ProfileStore()

    @Published private(set) var girls: [GirlProfile] = []
    @Published private(set) var stickers: [Sticker] = []
    @Published private(set) var messages: [ChatMessage] = []
    @Published private(set) var importJobs: [ImportJob] = []
    @Published var settings: AppSettings = AppSettings()

    private var candidates: [String: [ReplyCandidate]] = [:]
    private let io = DispatchQueue(label: "qg.profile.io", qos: .utility)

    private init() {
        load()
    }

    // MARK: 路径

    static var supportDir: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        let dir = base.appendingPathComponent("QGChatCoach", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private var storeURL: URL { Self.supportDir.appendingPathComponent("profile-store.json") }

    // MARK: 读写

    func load() {
        guard let data = try? Data(contentsOf: storeURL) else {
            QLog.step("profile: 无存档，空库启动")
            return
        }
        do {
            let snap = try JSONDecoder().decode(ProfileSnapshot.self, from: data)
            girls = snap.girls
            stickers = snap.stickers
            messages = snap.messages
            candidates = snap.candidates
            importJobs = snap.importJobs
            settings = snap.settings
            QLog.step("profile: 载入 \(girls.count) 人 / \(messages.count) 条消息 / \(stickers.count) 个表情包")
        } catch {
            QLog.step("profile 解析失败: \(error)")
        }
    }

    func save() {
        let snap = ProfileSnapshot(girls: girls, stickers: stickers, messages: messages,
                                   candidates: candidates, importJobs: importJobs,
                                   settings: settings)
        let url = storeURL
        io.async {
            do {
                let data = try JSONEncoder().encode(snap)
                try data.write(to: url, options: .atomic)
            } catch {
                QLog.step("profile 写盘失败: \(error)")
            }
        }
    }

    // MARK: 人

    @discardableResult
    func addGirl(_ girl: GirlProfile) -> GirlProfile {
        girls.append(girl)
        save()
        return girl
    }

    func update(_ girl: GirlProfile) {
        guard let i = girls.firstIndex(where: { $0.id == girl.id }) else { return }
        var g = girl
        g.updatedAt = Date()
        girls[i] = g
        save()
    }

    func removeGirl(_ id: UUID) {
        let dropped = messages.filter { $0.girlID == id }.map { $0.id.uuidString }
        girls.removeAll { $0.id == id }
        messages.removeAll { $0.girlID == id }
        importJobs.removeAll { $0.girlID == id }
        for key in dropped { candidates.removeValue(forKey: key) }
        save()
    }

    func girl(id: UUID) -> GirlProfile? { girls.first { $0.id == id } }

    /// 按最近一条消息时间倒序（没有消息的沉底）
    func sortedGirls() -> [GirlProfile] {
        girls.sorted { a, b in
            (a.lastMessageAt ?? a.updatedAt) > (b.lastMessageAt ?? b.updatedAt)
        }
    }

    // MARK: 消息

    func messages(for girlID: UUID) -> [ChatMessage] {
        messages.filter { $0.girlID == girlID }
            .sorted { ($0.sentAt, $0.orderKey) < ($1.sentAt, $1.orderKey) }
    }

    func lastHerMessage(for girlID: UUID) -> ChatMessage? {
        messages(for: girlID).last { $0.side == .her }
    }

    @discardableResult
    func appendMessage(_ msg: ChatMessage) -> ChatMessage {
        messages.append(msg)
        if let i = girls.firstIndex(where: { $0.id == msg.girlID }) {
            girls[i].lastMessageAt = max(girls[i].lastMessageAt ?? msg.sentAt, msg.sentAt)
            if msg.side == .her { girls[i].unread += 1 }
        }
        save()
        return msg
    }

    func appendMessages(_ list: [ChatMessage]) {
        messages.append(contentsOf: list)
        for girlID in Set(list.map { $0.girlID }) {
            guard let i = girls.firstIndex(where: { $0.id == girlID }) else { continue }
            let newest = list.filter { $0.girlID == girlID }.map { $0.sentAt }.max() ?? Date()
            girls[i].lastMessageAt = max(girls[i].lastMessageAt ?? newest, newest)
        }
        save()
    }

    func markRead(_ girlID: UUID) {
        guard let i = girls.firstIndex(where: { $0.id == girlID }) else { return }
        girls[i].unread = 0
        save()
    }

    // MARK: 候选

    func candidates(for messageID: UUID) -> [ReplyCandidate] {
        candidates[messageID.uuidString] ?? []
    }

    func setCandidates(_ list: [ReplyCandidate], for messageID: UUID) {
        candidates[messageID.uuidString] = list
        save()
    }

    func updateCandidate(_ cand: ReplyCandidate, for messageID: UUID) {
        let key = messageID.uuidString
        guard var list = candidates[key], let i = list.firstIndex(where: { $0.id == cand.id }) else { return }
        list[i] = cand
        candidates[key] = list
        save()
    }

    // MARK: 表情包

    @discardableResult
    func addSticker(_ s: Sticker) -> Sticker {
        if let i = stickers.firstIndex(where: { $0.fileName == s.fileName }) {
            stickers[i] = s
        } else {
            stickers.append(s)
        }
        save()
        return s
    }

    func sticker(id: UUID) -> Sticker? { stickers.first { $0.id == id } }

    /// 候选里只允许从这里挑：可用 + 情绪能对上 + 阶段不限或命中
    func pickableStickers(stage: String?, emotion: String?) -> [Sticker] {
        stickers.filter { s in
            guard s.usable else { return false }
            if let stage, !s.stages.isEmpty, !s.stages.contains(stage) { return false }
            if let emotion, !s.emotions.contains(emotion) { return false }
            return true
        }
    }

    // MARK: 导入任务

    @discardableResult
    func addImportJob(_ job: ImportJob) -> ImportJob {
        importJobs.append(job)
        save()
        return job
    }

    func finishImport(_ id: UUID, messageCount: Int, note: String? = nil) {
        guard let i = importJobs.firstIndex(where: { $0.id == id }) else { return }
        importJobs[i].state = .done
        importJobs[i].messageCount = messageCount
        importJobs[i].note = note
        save()
    }

    func failImport(_ id: UUID, note: String) {
        guard let i = importJobs.firstIndex(where: { $0.id == id }) else { return }
        importJobs[i].state = .failed
        importJobs[i].note = note
        save()
    }
}
