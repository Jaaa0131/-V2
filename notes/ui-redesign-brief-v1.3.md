# v1.3 定稿（按大王 2026-12-13 第三轮逐条回答）

1. **＋面板形态**：面板展开时**输入栏在上、功能面板在下**（与微信一致：聊天区被压缩，输入栏紧贴面板顶部）。输入栏＝左语音钮 · 中间输入框（框内右侧小麦克风）· 右笑脸 · 右＋。
2. **＋面板内容**：只放真有的 6 项——照片 / 拍摄 / 截图识图 / 导入聊天 / 表情包 / 文件 ZIP。不凑格、不留灰位。
3. **分类字段三个**：八类（她怎么走）＋ ABCD（她的底子）＋ 阶段 S1–S5。显示形如「浪漫女 · A 明骚 · S3」。资料页手动填写区：八类 / ABCD 底子 / 星座生日。
4. **「长期/短期」彻底移除**：不进女生资料、不进设置，不作为分类值出现（课程把它列为有毒用法）。
5. **八类说明**：列表页＋二级页，字段全部来自 `kb\kb_classify.json`（`axes[].classes[]` 的 def/signals/needs/turn_off/pace + `combinations[]` 的 give/pace/trap），不写死。
6. **发现页三条开场**：与对话页同一张候选卡，可改字、可复制、可展开分析。
7. **导入**：多张截图或 ZIP；排序规则＝截图内时间戳优先 → 无时间戳按文件名自然序 → 同文件内按气泡纵向位置；导入后给「按时间排好的预览」让大王确认一次再入库。
8. **表情包**：开放导入（相册/文件），AI 从库里挑；`emotion/intent/stage` 不全的不进候选；云端档开放后联网检索并给发送建议。

## 与代码的对应
`GirlType.swift`（八类 + ABCD + 阶段容器）、`ChatMessage.swift`（kind: text/image/sticker/screenshot）、`Sticker.swift`（usable 闸门 + ImportJob/ImportFormat/ImportState）、`ProfileStore.swift`（profile-store.json、排序、markRead、pickableStickers）。

## 能力再确认（当前 ipa 真有什么）
见 `notes\app-capability-checklist.md`：✅ 已有 / 🟡 半成品 / ⬜ 待做，逐条可勾。
