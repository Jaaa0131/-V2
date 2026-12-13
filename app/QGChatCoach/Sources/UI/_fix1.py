import io
p='ChatView.swift'; s=io.open(p,encoding='utf-8').read()
s = s.replace("import SwiftUI\n", "import SwiftUI\nimport PhotosUI\n",1)
s = s.replace("""    @State private var editing: ReplyCandidate?
    @State private var editingText = ""
""", "")
s = s.replace("""        .sheet(item: $editing) { cand in
            EditCandidateSheet(text: $editingText) { newText in
                if let msg = recentHerMessage() {
                    store.editCandidate(cand, to: newText, for: msg)
                }
                editing = nil
            }
        }
""", """        .sheet(item: $store.analysisFor) { msg in
            AnalysisSheet(message: msg)
        }
""")
# 铅笔弹窗：UUID 不满足 Identifiable，改用 isPresented
s = s.replace("""        .sheet(item: $editingID) { id in
            EditCandidateSheet(text: $buffer) { newText in
                if let cand = store.candidates(for: message).first(where: { $0.id == id }) {
                    store.editCandidate(cand, to: newText, for: message)
                }
                editingID = nil
            }
        }""", """        .sheet(isPresented: Binding(get: { editingID != nil }, set: { if !$0 { editingID = nil } })) {
            EditCandidateSheet(text: $buffer) { newText in
                if let id = editingID,
                   let cand = store.candidates(for: message).first(where: { $0.id == id }) {
                    store.editCandidate(cand, to: newText, for: message)
                }
                editingID = nil
            }
        }""")
io.open(p,'w',encoding='utf-8').write(s); print('ok', 'PhotosUI' in s, 'analysisFor' in s)
