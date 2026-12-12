import XCTest
@testable import QGChatCoach

/// 检索层金标准：Swift BM25 必须与 scripts/retrieve.py 在同一份索引上给出同样的 top-3。
///
/// 为什么值得单独锁：检索决定 few-shot 片段，片段决定模型输出。
/// 召回错案例时模型会学一段完全不同情境的台词，而报告里的分数看起来完全正常 ——
/// 这是最难被用户察觉、也最难复现的失效。
final class BM25GoldenTests: XCTestCase {

    struct Golden: Decodable {
        let meta: Meta
        let cases: [Row]
    }
    struct Meta: Decodable {
        let nDocs: Int
        let avgdl: Double
        let top: Int
        enum CodingKeys: String, CodingKey { case nDocs = "n_docs", avgdl, top }
    }
    struct Row: Decodable {
        let query: String
        let tag: String
        let hits: [Hit]
    }
    struct Hit: Decodable {
        let id: String
        let score: Double
    }

    private var kb: KnowledgeBase!

    override func setUpWithError() throws {
        kb = try XCTUnwrap(KnowledgeBase.load(), "知识库资源未打进 bundle")
    }

    /// 同 EngineParityTests：bundle 布局不猜，三处都试。
    private static func resourceURL(_ name: String) -> URL? {
        let b = Bundle(for: Self.self)
        return b.url(forResource: name, withExtension: "json")
            ?? b.url(forResource: name, withExtension: "json", subdirectory: "Fixtures")
            ?? b.url(forResource: name, withExtension: "json", subdirectory: "Tests/Fixtures")
    }

    private func golden() throws -> Golden {
        let url = try XCTUnwrap(Self.resourceURL("retrieval_golden"),
                                "retrieval_golden.json 不在测试 bundle 里")
        return try JSONDecoder().decode(Golden.self, from: Data(contentsOf: url))
    }

    func testIndexMeta() throws {
        let g = try golden()
        XCTAssertEqual(kb.index.N, g.meta.nDocs, "App 索引文档数变了 —— 重新跑 build_app_kb.py")
        XCTAssertEqual(kb.index.avgdl, g.meta.avgdl, accuracy: 0.05, "avgdl 变了，索引与金标准不同步")
    }

    func testTopHitsMatchPython() throws {
        let g = try golden()
        var bad: [String] = []

        for row in g.cases {
            let got = kb.index.search(row.query, top: g.meta.top)
            let gotIDs = got.map(\.doc.id)
            let wantIDs = row.hits.map(\.id)
            if gotIDs != wantIDs {
                bad.append("[\(row.tag)] «\(row.query)» id \(gotIDs) ≠ \(wantIDs)")
                continue
            }
            for (i, h) in row.hits.enumerated() where abs(got[i].score - h.score) > 0.02 {
                bad.append("[\(row.tag)] «\(row.query)» #\(i) 分数 \(got[i].score) ≠ \(h.score)")
            }
        }

        XCTAssertTrue(bad.isEmpty, "检索与 Python 不一致 \(bad.count) 处：\n" + bad.prefix(8).joined(separator: "\n"))
    }

    /// 情境加权必须起作用：拒绝类 query 的 top1 该是 stats.rejects > 0 的案例。
    func testFeatureHintScoringActuallyBites() throws {
        let g = try golden()
        for row in g.cases where row.tag == "拒绝" || row.tag == "邀约" {
            let top = kb.index.search(row.query, top: 1).first
            let doc = try XCTUnwrap(top?.doc, "[\(row.tag)] 无命中")
            if row.tag == "拒绝" {
                XCTAssertGreaterThan((doc.stats["rejects"] as? Int) ?? 0, 0,
                                     "[拒绝] top1=\(doc.id) 没有任何 rejects —— 情境加权失效")
            } else {
                XCTAssertGreaterThan((doc.stats["invites"] as? Int) ?? 0, 0,
                                     "[邀约] top1=\(doc.id) 没有任何 invites")
            }
        }
    }

    /// 只该召回真实对话案例；课件文档混进来会被当成「她说过的话」
    func testOnlyChatDocsRetrieved() throws {
        let g = try golden()
        for row in g.cases {
            for d in kb.index.search(row.query, top: 5) {
                XCTAssertEqual(d.doc.kind, "chat", "「\(row.query)」召回了非对话文档 \(d.doc.id)(\(d.doc.kind))")
            }
        }
    }

    /// 滑窗片段：非空、不超长、caseID 落在召回集合内
    func testSnippetWindow() throws {
        let retriever = CaseRetriever(index: kb.index)
        let g = try golden()
        for row in g.cases {
            let snips = retriever.retrieve(row.query, topCases: 3, topSnippets: 2)
            guard !snips.isEmpty else {
                XCTFail("「\(row.query)」没产出片段")
                continue
            }
            let recalled = Set(kb.index.search(row.query, top: 3).map(\.doc.id))
            for s in snips {
                XCTAssertTrue(recalled.contains(s.caseID), "片段来自未召回案例 \(s.caseID)")
                XCTAssertFalse(s.text.isEmpty)
                XCTAssertLessThan(s.text.count, 1200, "片段过长会吃掉 prompt 预算")
            }
        }
    }
}
