import Foundation

/// BM25 索引 —— 照搬 retrieve.py 的打分公式，不做任何"改进"。
///
/// idf = log(1 + (N - df + 0.5)/(df + 0.5))
/// score += idf * tf*(k1+1)/(tf + k1*(1-b+b*dl/avgdl)) * min(qtf,3)^0.5
///
/// 用 JSONSerialization 而不是 Codable：postings 是 12000+ 个 token 到 [[Int,Int]] 的
/// 字典，Codable 的逐键 decode 在这个量级上明显慢，而且类型推断容易在 `[Any]` 上炸。
final class BM25Index {
    struct Doc {
        let id: String
        let source: String
        let module: String
        let kind: String
        let length: Int
        let stats: [String: Any]
        let herFirst: String
    }

    let docs: [Doc]
    let df: [String: Int]
    let postings: [String: [(doc: Int, tf: Int)]]
    let N: Int
    let avgdl: Double
    let k1: Double
    let b: Double

    init(json: [String: Any]) {
        let meta = (json["meta"] as? [String: Any]) ?? [:]
        N = (meta["n_docs"] as? Int) ?? 0
        avgdl = (meta["avgdl"] as? Double) ?? 2800
        k1 = (meta["k1"] as? Double) ?? 1.5
        b = (meta["b"] as? Double) ?? 0.75

        docs = ((json["docs"] as? [[String: Any]]) ?? []).map { d in
            Doc(id: d["id"] as? String ?? "",
                source: d["source"] as? String ?? "",
                module: d["module"] as? String ?? "",
                kind: d["kind"] as? String ?? "chat",
                length: d["length"] as? Int ?? 0,
                stats: d["stats"] as? [String: Any] ?? [:],
                herFirst: d["her_first"] as? String ?? "")
        }
        df = (json["df"] as? [String: Int]) ?? [:]
        var p: [String: [(Int, Int)]] = [:]
        if let raw = json["postings"] as? [String: [[Int]]] {
            p.reserveCapacity(raw.count)
            for (tok, list) in raw {
                p[tok] = list.compactMap { pair in
                    pair.count >= 2 ? (pair[0], pair[1]) : nil
                }
            }
        }
        postings = p
    }

    static func loadBundled() -> BM25Index? {
        guard let obj = BundleResource.object("case_index", "json") else { return nil }
        return BM25Index(json: obj)
    }

    /// retrieve.py 用 json.dumps(stats) 做「暧昧」判定，这里等价地把所有字符串值拼起来
    private func statsBlob(_ st: [String: Any]) -> String {
        st.values.compactMap { $0 as? String }.joined()
    }

    /// 第一段：文档级打分（含情境加权与密度折扣，顺序与 retrieve.py 一致）
    func search(_ text: String, top: Int = 3) -> [(doc: Doc, score: Double)] {
        let q = Tokenizer.qtf(text)
        guard !q.isEmpty else { return [] }
        var scores = [Double](repeating: 0, count: N)

        for (tok, qf) in q {
            guard let plist = postings[tok], let nt = df[tok] else { continue }
            let idf = log(1 + (Double(N) - Double(nt) + 0.5) / (Double(nt) + 0.5))
            for e in plist where e.doc < N {
                let dl = Double(docs[e.doc].length)
                let denom = Double(e.tf) + k1 * (1 - b + b * dl / avgdl)
                scores[e.doc] += idf * (Double(e.tf) * (k1 + 1) / denom) * pow(Double(min(qf, 3)), 0.5)
            }
        }

        // 情境加权：结构相似而非词面相似
        for (feat, words) in CaseRetriever.featureHints where TextNorm.hasAny(text, words) {
            for i in 0..<N {
                let st = docs[i].stats
                switch feat {
                case "拒绝" where (st["rejects"] as? Int ?? 0) > 0:
                    scores[i] += 0.8
                case "邀约" where (st["invites"] as? Int ?? 0) > 0:
                    scores[i] += 0.6
                case "冷淡" where (st["her_avg_chars"] as? Double ?? 0) < 6:
                    scores[i] += 0.5
                case "主动" where (st["first_side"] as? String) == "her":
                    scores[i] += 0.5
                case "暧昧" where statsBlob(st).contains("喜欢"):
                    scores[i] += 0.3
                default:
                    break
                }
            }
        }
        // 只留真实聊天案例
        for i in 0..<N where docs[i].kind != "chat" {
            scores[i] = 0
        }
        // 对话密度折扣：课件字幕多的案例按密度打折
        for i in 0..<N {
            let density = (docs[i].stats["density"] as? Double) ?? 0.6
            scores[i] *= 0.7 + 0.6 * density
        }

        let order = (0..<N).sorted { scores[$0] > scores[$1] }.prefix(top)
        return order.filter { scores[$0] > 0 }
            .map { (doc: docs[$0], score: (scores[$0] * 100).rounded() / 100) }
    }
}
