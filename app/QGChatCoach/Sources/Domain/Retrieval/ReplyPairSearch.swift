import Foundation

/// 句级检索 —— scripts/retrieve_pairs.py 的 `search()` 逐行移植。
///
/// 索引在 bundle 的 `reply_index.json`（244 对 / 701 token），整份读进内存。
/// 打分 = BM25 + 六个经验项，每一项都对应一个实测病：
///   同 intent ×1.5 / 同 band ×1.2 → 打法要对，不是句式像
///   density 折扣 0.7+0.6d          → 一侧 OCR 拼错的「她」要降权
///   长回复 ×0.8 / 带问号 ×0.85     → 长回复教出话痨，问号教出连环问
///   与她重合 ≥0.6 ×0.5             → 那是复读，当示范等于教复读
enum ReplyPairSearch {
    struct Doc {
        let id: String
        let her: String
        let reply: String
        let intent: String
        let band: String
        let stage: String
        let caseID: String
        let turn: Int
        let len: Int
        let density: Double
    }

    struct Hit {
        let her: String
        let reply: String
        let score: Double
        let intent: String
        let band: String
        let caseID: String
        let turn: Int
    }

    final class Index {
        let docs: [Doc]
        let df: [String: Int]
        let postings: [String: [(doc: Int, tf: Int)]]
        let anchorDf: [String: Int]
        let anchorCorpusDocs: Int
        let nDocs: Int
        let avgdl: Double
        let k1: Double
        let b: Double
        /// Python 在 load() 时算的 `_dl`：她这句的 token 数
        let docLens: [Int]

        init(json: [String: Any]) {
            let meta = json["meta"] as? [String: Any] ?? [:]
            nDocs = Self.int(meta["n_docs"]) ?? 0
            avgdl = Self.double(meta["avgdl"]) ?? 1
            k1 = Self.double(meta["k1"]) ?? 1.5
            b = Self.double(meta["b"]) ?? 0.75
            anchorCorpusDocs = Self.int(meta["anchor_corpus_docs"]) ?? 1

            docs = ((json["docs"] as? [[String: Any]]) ?? []).map { d in
                Doc(id: d["id"] as? String ?? "",
                    her: d["her"] as? String ?? "",
                    reply: d["reply"] as? String ?? "",
                    intent: d["intent"] as? String ?? "",
                    band: d["band"] as? String ?? "",
                    stage: d["stage"] as? String ?? "",
                    caseID: d["case"] as? String ?? "",
                    turn: d["turn"] as? Int ?? 0,
                    len: d["len"] as? Int ?? 0,
                    density: Self.double(d["density"]) ?? 0.5)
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
            anchorDf = (json["anchor_df"] as? [String: Int]) ?? [:]
            docLens = docs.map { Tokenizer.tokens($0.her).count }
        }

        static func int(_ v: Any?) -> Int? {
            if let i = v as? Int { return i }
            if let d = v as? Double { return Int(d) }
            return nil
        }

        static func double(_ v: Any?) -> Double? {
            if let d = v as? Double { return d }
            if let i = v as? Int { return Double(i) }
            return nil
        }
    }

    static func loadBundled() -> Index? {
        guard let obj = BundleResource.object("reply_index", "json") else { return nil }
        return Index(json: obj)
    }

    /// Python `_jaccard`：token 集合的交并比
    static func jaccard(_ a: String, _ b: String) -> Double {
        let sa = Set(Tokenizer.tokens(a)), sb = Set(Tokenizer.tokens(b))
        guard !sa.isEmpty, !sb.isEmpty else { return 0 }
        return Double(sa.intersection(sb).count) / Double(sa.union(sb).count)
    }

    static func search(_ text: String, k: Int = 3, intent: String? = nil,
                       band: String? = nil, in idx: Index) -> [Hit] {
        let q = Tokenizer.tokens(text).filter { idx.postings[$0] != nil }
        guard !q.isEmpty else { return [] }

        var scores: [Int: Double] = [:]
        for tok in Set(q) {
            let dfi = idx.df[tok] ?? 0
            let idf = log(1 + (Double(idx.nDocs) - Double(dfi) + 0.5) / (Double(dfi) + 0.5))
            for e in idx.postings[tok] ?? [] {
                guard e.doc < idx.docs.count else { continue }
                let norm = 1 - idx.b + idx.b * Double(idx.docLens[e.doc]) / max(1.0, idx.avgdl)
                scores[e.doc, default: 0] += idf * Double(e.tf) * (idx.k1 + 1)
                    / (Double(e.tf) + idx.k1 * norm)
            }
        }

        var scored: [(index: Int, hit: Hit)] = []
        for (i, base) in scores {
            let d = idx.docs[i]
            var s = base
            if let intent, d.intent == intent { s *= 1.5 }
            if let band, d.band == band { s *= 1.2 }
            s *= 0.7 + 0.6 * d.density
            if d.len > 25 { s *= 0.8 }
            if d.reply.contains("？") || d.reply.contains("?") { s *= 0.85 }
            if jaccard(text, d.reply) >= 0.6 { s *= 0.5 }
            scored.append((i, Hit(her: d.her, reply: d.reply,
                                  score: (s * 1000).rounded() / 1000,
                                  intent: d.intent, band: d.band,
                                  caseID: d.caseID, turn: d.turn)))
        }
        // 同分按文档序，保证「同样的输入永远同样三条」
        scored.sort { $0.hit.score == $1.hit.score ? $0.index < $1.index : $0.hit.score > $1.hit.score }
        return scored.prefix(k).map(\.hit)
    }

    /// Python `pickup_of`：他这句从她原话里接住了哪些词
    static func pickup(of her: String, reply: String, k: Int = 2) -> [String] {
        let grams = Tokenizer.tokens(her).filter { g in
            !g.isEmpty && g.count >= 1 && reply.contains(g)
                && !AnchorExtractor.stopGrams.contains(g)
                && Set(g).intersection(AnchorExtractor.void).isEmpty
        }
        var out: [String] = []
        for g in Set(grams).sorted(by: { $0.count > $1.count }) {
            if !out.contains(where: { $0.contains(g) }) { out.append(g) }
        }
        return Array(out.prefix(k))
    }
}
