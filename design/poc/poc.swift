// poc.swift — 检索 + 提示词组装 PoC（不加载模型，纯 Foundation，无第三方依赖）
// 编译运行（Mac）:
//   cd qg-study/design/poc && swiftc -O poc.swift -o poc
//   ./poc ../../kb ../../design/poc-out
// 与 qg-study/scripts/retrieve.py 同构（CJK 二元组 + BM25 k1=1.5/b=0.75 + 情境加权），
// 新增两处：① 案例内 6 轮滑窗定位 ② §3.1 Profile A 预算组装。
import Foundation

let kbDir = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "qg-study/kb"
let outDir = CommandLine.arguments.count > 2 ? CommandLine.arguments[2] : "qg-study/design/poc-out"

func readData(_ p: String) -> Data {
    guard let d = FileManager.default.contents(atPath: p) else { fatalError("读不到 \(p)") }
    return d
}
func readJSON(_ p: String) -> [String: Any] {
    guard let o = try? JSONSerialization.jsonObject(with: readData(p)) as? [String: Any]
    else { fatalError("JSON 解析失败 \(p)") }
    return o
}

// MARK: 1) 分词：连续汉字取相邻二元组，长度 1 保留单字；拉丁词取 >=2 字母并小写
func tokenize(_ s: String) -> [String] {
    var out: [String] = [], cjk: [Character] = [], latin = ""
    func flushCJK() {
        if cjk.count > 1 {
            for i in 0..<(cjk.count - 1) { out.append(String(cjk[i]) + String(cjk[i + 1])) }
        } else if cjk.count == 1 { out.append(String(cjk[0])) }
        cjk.removeAll()
    }
    func flushLatin() { if latin.count >= 2 { out.append(latin.lowercased()) }; latin = "" }
    for ch in s {
        if ("\u{4e00}"..."\u{9fff}").contains(ch) { flushLatin(); cjk.append(ch) }
        else if ch.isASCII && ch.isLetter { flushCJK(); latin.append(ch) }
        else { flushCJK(); flushLatin() }
    }
    flushCJK(); flushLatin()
    return out
}

// MARK: 2) 索引：直接吃 case_index.json；docs 里没有 dl 时用倒排表反推，避免格式耦合
struct Index {
    let n: Int, avgdl: Double, k1: Double, b: Double
    let df: [String: Int], postings: [String: [(Int, Int)]], dl: [Int], stats: [[String: Double]]

    init(_ r: [String: Any]) {
        let m = r["meta"] as? [String: Any] ?? [:]
        let nDocs = m["n_docs"] as? Int ?? 0
        let avg = m["avgdl"] as? Double ?? 0
        n = nDocs
        avgdl = avg > 0 ? avg : 1
        k1 = m["k1"] as? Double ?? 1.5
        b = m["b"] as? Double ?? 0.75
        df = r["df"] as? [String: Int] ?? [:]
        var p: [String: [(Int, Int)]] = [:]
        for (k, v) in r["postings"] as? [String: [[Int]]] ?? [:] {
            p[k] = v.compactMap { e -> (Int, Int)? in e.count >= 2 ? (e[0], e[1]) : nil }
        }
        postings = p
        let docs = r["docs"] as? [[String: Any]] ?? []
        var dls = docs.map { ($0["dl"] as? Int) ?? 0 }
        if dls.isEmpty || dls.allSatisfy({ $0 == 0 }) {
            dls = Array(repeating: 0, count: nDocs)
            for (_, v) in p { for (d, tf) in v where d < dls.count { dls[d] += tf } }
        }
        dl = dls
        stats = docs.map { d in
            var s: [String: Double] = [:]
            for (k, v) in d["stats"] as? [String: Any] ?? [:] {
                if let x = v as? Double { s[k] = x } else if let x = v as? Int { s[k] = Double(x) }
            }
            return s
        }
    }
}

// MARK: 3) BM25（公式与 retrieve.py 逐项一致）
func bm25(_ idx: Index, _ q: [String]) -> [Double] {
    var s = Array(repeating: 0.0, count: idx.n)
    var qtf: [String: Int] = [:]
    for t in q { qtf[t, default: 0] += 1 }
    for (t, qc) in qtf {
        guard let dfv = idx.df[t], dfv > 0, let list = idx.postings[t] else { continue }
        let idf = log(1 + (Double(idx.n) - Double(dfv) + 0.5) / (Double(dfv) + 0.5))
        for (d, tf) in list where d < s.count {
            let denom = Double(tf) + idx.k1 * (1 - idx.b + idx.b * Double(idx.dl[d]) / idx.avgdl)
            s[d] += idf * (Double(tf) * (idx.k1 + 1) / denom) * pow(min(Double(qc), 3), 0.5)
        }
    }
    return s
}

// MARK: 4) 情境加权（retrieve.py FEATURE_HINTS 的同义实现）
func featureBonus(_ st: [String: Double], _ q: String) -> Double {
    let rejects = ["不", "别", "算了", "下次", "没空", "改天", "忙"]
    let invites = ["要不要", "一起", "有空", "出来", "周末", "见面"]
    var r = 0.0
    if rejects.contains(where: { q.contains($0) }) { r += 0.8 * min(st["rejects"] ?? 0, 3) / 3 }
    if invites.contains(where: { q.contains($0) }) { r += 0.6 * min(st["invites"] ?? 0, 3) / 3 }
    if let avg = st["her_avg_chars"], avg > 0, avg < 8 { r += 0.5 }
    return r
}

// MARK: 5) 案例库
// kinds 与 turns 平行：kind=talk 才是真实对话；note 是讲师批注（「有窗口」「对方进了框架」），
// mid 是课件字幕条。后两者坐标落在 her/me 区间，只按 side 过滤会漏过去 → 被当成她说过的话。
struct Case { let id: String; let turns: [(String, String)]; let kinds: [String] }   // (side, text)

func loadCases(_ p: String) -> [Case] {
    let txt = String(data: readData(p), encoding: .utf8) ?? ""
    return txt.split(separator: "\n").compactMap { line -> Case? in
        guard let d = line.data(using: .utf8),
              let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { return nil }
        let raw = o["turns"] as? [[String: Any]] ?? []
        let turns = raw.map {
            (($0["side"] as? String) ?? "?", ($0["text"] as? String) ?? "")
        }
        let kinds = raw.map { ($0["kind"] as? String) ?? "talk" }
        return Case(id: (o["id"] as? String) ?? "?", turns: turns, kinds: kinds)
    }
}

// MARK: 6) 案例内滑窗定位：6 轮窗、步长 3，idf 覆盖打分 + 窗长惩罚
// 滑窗只在 kind=talk 的下标上走，窗口正文也就只含真实对话。
func bestWindow(_ c: Case, _ q: [String], _ idf: [String: Double]) -> (Double, String) {
    let talkIdx = c.kinds.indices.filter { c.kinds[$0] == "talk" }
    guard !talkIdx.isEmpty else { return (0, "") }
    var best: (Double, String) = (0, "")
    var start = 0
    while start < talkIdx.count {
        let end = min(start + 6, talkIdx.count)
        let text = talkIdx[start..<end].map { i -> String in
            (c.turns[i].0 == "me" ? "我：" : "她：") + c.turns[i].1
        }.joined(separator: "\n")
        let toks = Set(tokenize(text))
        var sc = 0.0
        for t in Set(q) where toks.contains(t) { sc += idf[t] ?? 1 }
        sc /= (1 + 0.0015 * Double(text.count))
        if sc > best.0 { best = (sc, text) }
        if end == talkIdx.count { break }
        start += 3
    }
    return best
}

// MARK: 7) 预算组装（§3.1 Profile A：单字≈1 token，按字符裁）
func clip(_ s: String, _ n: Int) -> String { s.count <= n ? s : String(s.prefix(n)) + "…" }

func assemble(intent: String, stage: String, score: Int, snippets: String, record: [String]) -> String {
    let sys = """
    你是中文情感聊天教练。只输出 JSON：{"replies":[{"tone":"稳","text":"..."},{"tone":"进","text":"..."},{"tone":"退","text":"..."}],"why":"一句话"}
    硬约束：只依据 <record> 里 <her> 的原话，禁止补充她没说过的事实；每条 <=40 字；不解释过程。
    """
    return [sys,
            "<kb>意图=\(intent) 阶段=\(stage) 兴趣分=\(score)/10</kb>",
            "<cases>\n" + clip(snippets, 400) + "\n</cases>",
            "<record>\n" + clip(record.joined(separator: "\n"), 900) + "\n</record>",
            "<out>只输出 JSON</out>"].joined(separator: "\n\n")
}

// MARK: 8) 20 条样本 → 检索 → 组装 → 落盘
let idx = Index(readJSON(kbDir + "/case_index.json"))
let cases = loadCases(kbDir + "/cases_clean.jsonl")
print("索引: n_docs=\(idx.n) avgdl=\(idx.avgdl) k1=\(idx.k1) b=\(idx.b) df=\(idx.df.count) 案例=\(cases.count)")

var idf: [String: Double] = [:]
for (t, dfv) in idx.df where dfv > 0 {
    idf[t] = log(1 + (Double(idx.n) - Double(dfv) + 0.5) / (Double(dfv) + 0.5))
}

var queries: [(Int, Int, String)] = []
for (ci, c) in cases.enumerated() {
    if queries.count >= 20 { break }
    let hers = c.turns.enumerated().filter {
        $0.element.0 == "her" && c.kinds[$0.offset] == "talk" && $0.element.1.count >= 6
    }
    if let f = hers.first { queries.append((ci, f.offset, f.element.1)) }
    if queries.count < 20, hers.count > 3 { let m = hers[hers.count / 2]; queries.append((ci, m.offset, m.element.1)) }
}

try? FileManager.default.createDirectory(atPath: outDir + "/prompts", withIntermediateDirectories: true)
var totalChars = 0
for (qi, item) in queries.enumerated() {
    let (ci, ti, qtext) = item
    let q = tokenize(qtext)
    var scores = bm25(idx, q)
    for d in 0..<scores.count where d < idx.stats.count { scores[d] += featureBonus(idx.stats[d], qtext) }
    let top3 = scores.enumerated().sorted { $0.element > $1.element }.prefix(3).map { $0.offset }
    var wins: [(Double, String)] = []
    for d in top3 where d < cases.count { wins.append(bestWindow(cases[d], q, idf)) }
    wins.sort { $0.0 > $1.0 }
    let snippets = wins.prefix(2).map { $0.1 }.joined(separator: "\n--\n")
    // record 取她这一句之前的 16 轮真实对话（跳过 note / mid，否则模型会把批注当口供）
    let prior = (0..<ti).filter { cases[ci].kinds[$0] == "talk" }.suffix(16)
    let rec = prior.map { i -> String in
        (cases[ci].turns[i].0 == "me" ? "我：" : "她：") + cases[ci].turns[i].1
    }
    let prompt = assemble(intent: "待规则判定", stage: "S?", score: 0, snippets: snippets, record: rec)
    totalChars += prompt.count
    let name = String(format: "%@/prompts/%02d.txt", outDir, qi + 1)
    try? prompt.write(toFile: name, atomically: true, encoding: .utf8)
    let hit = top3.prefix(2).map { String(format: "%d:%.2f", $0, scores[$0]) }.joined(separator: " ")
    print(String(format: "%02d 案例%@ 命中[%@] 片段%d字 prompt%d字  query=%@",
                 qi + 1, cases[ci].id, hit, snippets.count, prompt.count, clip(qtext, 18)))
}
print("平均 prompt 字符数（≈token）= \(totalChars / max(queries.count, 1))  → 落盘 \(outDir)/prompts/")
