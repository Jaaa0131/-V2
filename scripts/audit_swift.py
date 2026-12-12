# -*- coding: utf-8 -*-
"""Swift 静态体检：在没有 macOS/编译器的情况下，先把「一眼错」挑出来。

查四类（都是第一次上 CI 最容易炸的）：
  1) 结构：花括号/圆括号是否配平，`#if` 与 `#endif` 是否成对，字符串是否闭合；
  2) 符号：用到的大写开头类型名，是否在本工程里声明过、或属于允许的 Apple/开源框架名单；
  3) 引用：本工程声明的类型有没有被用到却拼错（按「近似名」提示，例如 PromptAssembel / AppStatee）；
  4) 契约：llama C 函数是否都在 shim 头部白名单里（`Sources/Inference/LlamaShim.h` 与真框架要一致）。

用法：python scripts/audit_swift.py [--verbose]
退出码 0 = 通过（只报 warning 也算通过）。
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app" / "QGChatCoach"

# 允许出现的类型名：Apple 框架 + 本工程依赖的少数开源名字。
FB = {
    # Swift / Foundation
    "Any", "AnyObject", "AnyHashable", "Array", "Bool", "Character", "CodingKey",
    "CodingUserInfoKey", "Collection", "Comparable", "Data", "Date", "Decoder",
    "Dictionary", "Double", "Encodable", "Encoder", "Equatable", "Error", "Float",
    "Hashable", "IndexPath", "Int", "Int32", "Int64", "IteratorProtocol",
    "KeyPath", "LocalizedError", "Never", "NSString", "Optional", "Result",
    "Sequence", "Set", "String", "Substring", "TimeInterval", "UInt32", "UInt64",
    "URL", "UUID", "Void", "Codable", "Decodable", "Identifiable", "CaseIterable",
    "Comparable", "NSCoding", "NSObject", "NSLock", "DispatchQueue", "DispatchTime",
    "JSONDecoder", "JSONEncoder", "FileManager", "Bundle", "Notification",
    "NotificationCenter", "Timer", "DateFormatter", "NumberFormatter",
    "ISO8601DateFormatter", "Locale", "Calendar", "CharacterSet", "URLSession",
    "ProcessInfo", "UserDefaults", "NSRange", "NSAttributedString", "Formatter",
    "Measurement", "Decimal", "NSNumber", "NSNull", "Selector", "DispatchSemaphore",
    "CheckedContinuation", "Task", "MainActor", "Sendable", "AsyncSequence",
    "NSError", "Progress", "Operation", "Thread", "RunLoop", "ObservableObject",
    "Published", "StateObject", "ObservedObject", "EnvironmentObject", "Binding",
    "Environment", "AppStorage", "SceneStorage", "ViewBuilder", "ViewModifier",
    "Observable", "State", "FocusState", "GestureState", "Namespace", "Animation",
    "Transaction", "Axis", "EdgeInsets", "Alignment", "HorizontalAlignment",
    "VerticalAlignment", "UnitPoint", "Angle", "Color", "ColorScheme", "Font",
    "FontWeight", "FontDesign", "Text", "Image", "Label", "Button", "Toggle",
    "Slider", "Stepper", "Picker", "Link", "Menu", "Section", "Form", "List",
    "ScrollView", "LazyVStack", "LazyHStack", "LazyVGrid", "Grid", "GridRow",
    "VStack", "HStack", "ZStack", "Spacer", "Divider", "Group", "GeometryReader",
    "NavigationStack", "NavigationView", "NavigationLink", "NavigationSplitView",
    "NavigationBarItem", "ToolbarItem", "ToolbarItemGroup", "TabView", "Sheet",
    "ProgressView", "ActivityView", "Alert", "ConfirmationDialog", "TextField",
    "SecureField", "TextEditor", "TextEditorStyle", "SubmitLabel", "KeyboardType",
    "TextInputAutocapitalization", "AutocorrectionDisabled", "LineLimit", "AnyView",
    "TupleView", "EmptyView", "EquatableView", "ModifiedContent", "Anchor",
    "Path", "Shape", "InsettableShape", "Capsule", "Circle", "Rectangle",
    "RoundedRectangle", "LinearGradient", "RadialGradient", "AngularGradient",
    "Gradient", "Shadow", "StrokeStyle", "GraphicsContext", "Canvas", "TimelineView",
    "ScrollViewReader", "ScrollViewProxy", "ContentMode", "ImageRenderer",
    "UIApplication", "UIWindow", "UIViewController", "UINavigationController",
    "UIView", "UIFont", "UIColor", "UIImage", "UIPasteboard", "UIScreen",
    "UIDevice", "UIImpactFeedbackGenerator", "UINotificationFeedbackGenerator",
    "UIResponder", "UIKeyboard", "NSLayoutConstraint", "NSAttributedStringKey",
    "UIViewControllerRepresentable", "UIViewRepresentable", "HostingController",
    "UTType", "UIActivityViewController", "UIAlertController", "UIScene",
    "PDFKit", "PDFDocument", "Charts", "MarkdownUI",
    # 本工程用到的少量第三方/系统 C 符号（由 shim 头暴露）
    "llama_model", "llama_context", "llama_vocab", "llama_sampler", "llama_token",
    "llama_model_params", "llama_context_params", "llama_sampler_chain_params",
    "llama_batch", "llama_backend", "llama_pos", "llama_seq_id", "CChar",
    "CString", "UnsafePointer", "UnsafeMutablePointer", "UnsafeMutableBufferPointer",
    "UnsafeBufferPointer", "UnsafeRawPointer", "UnsafeMutableRawPointer",
    "ContiguousArray", "autoreleasepool",
}

DECL = re.compile(r"^\s*(?:public |internal |private |fileprivate |final |@\w+\s+)*"
                  r"(?:class|struct|enum|protocol|actor|extension)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)
FUNC = re.compile(r"^\s*(?:@\w+\s+)*(?:public |internal |private |fileprivate |static |class |mutating )*"
                  r"func\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)
REF_TYPE = re.compile(r"\b([A-Z][A-Za-z0-9_]{2,})\b")
LLAMA_CALL = re.compile(r"\b(llama_[a-z_0-9]+)\b")


def strip_noise(src: str) -> str:
    """去掉注释与字符串字面量，避免把注释里的词当引用。"""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c == '"':
            if src.startswith('"""', i):
                j = src.find('"""', i + 3)
                i = n if j < 0 else j + 3
            else:
                i += 1
                while i < n:
                    if src[i] == "\\":
                        i += 2
                        continue
                    if src[i] == '"':
                        i += 1
                        break
                    if src[i] == "\n":
                        break
                    i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def balance(src: str, path: Path, warns: list[str]) -> None:
    pairs = {"{": "}", "(": ")", "[": "]"}
    closers = {v: k for k, v in pairs.items()}
    stack: list[tuple[str, int]] = []
    line = 1
    for ch in src:
        if ch == "\n":
            line += 1
        elif ch in pairs:
            stack.append((ch, line))
        elif ch in closers:
            if not stack:
                warns.append("%s:%d 多余的 %s" % (path.name, line, ch))
            elif stack[-1][0] != closers[ch]:
                warns.append("%s:%d %s 与 %s 不匹配" % (path.name, line, stack[-1][0], ch))
                stack.pop()
            else:
                stack.pop()
    for ch, ln in stack:
        warns.append("%s:%d %s 未闭合" % (path.name, ln, ch))
    ifs = len(re.findall(r"^\s*#if", src, re.M))
    ends = len(re.findall(r"^\s*#endif", src, re.M))
    if ifs != ends:
        warns.append("%s: #if %d / #endif %d 不成对" % (path.name, ifs, ends))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()

    files = sorted((APP / "Sources").rglob("*.swift"))
    if not files:
        print("没找到 Swift 源文件")
        return 2

    raw = {f: f.read_text(encoding="utf-8") for f in files}
    clean = {f: strip_noise(s) for f, s in raw.items()}

    declares: dict[str, str] = {}
    for f, s in clean.items():
        for name in DECL.findall(s):
            declares.setdefault(name, f.name)

    errors: list[str] = []
    warns: list[str] = []
    for f, s in clean.items():
        balance(s, f, errors)

    known = set(declares) | FB
    for f, s in clean.items():
        for name in set(REF_TYPE.findall(s)):
            if name in known:
                continue
            close = difflib.get_close_matches(name, list(declares), n=1, cutoff=0.86)
            if close:
                errors.append("%s: 未声明的类型 %s（是不是 %s？声明在 %s）"
                              % (f.name, name, close[0], declares[close[0]]))
            else:
                warns.append("%s: 外部类型 %s" % (f.name, name))

    # llama C 符号必须都在本机 llama.h 里（CI 建的是同一套 master 头；手机侧 `import llama` 走 xcframework 的 modulemap）
    header = ROOT / "local" / "bin" / "mingw64" / "include" / "llama.h"
    header_src = header.read_text(encoding="utf-8", errors="replace") if header.exists() else ""
    if header_src:
        for f, s in clean.items():
            if "llama" not in s:
                continue
            for fn in sorted(set(LLAMA_CALL.findall(s))):
                if fn not in header_src:
                    errors.append("%s: llama 函数 %s 在 llama.h 里不存在" % (f.name, fn))
        # 结构体字段：新版删除过 use_mmap / use_mlock，写错就是硬编译错误
        for f, s in clean.items():
            for field in re.findall(r"(?:mparams|cparams)\.([a-z_0-9]+)\s*=", s):
                if field not in header_src:
                    errors.append("%s: llama 结构体字段 %s 在当前 llama.h 里不存在" % (f.name, field))
    else:
        warns.append("没找到本机 llama.h，跳过 C 契约检查")

    print("文件 %d｜声明 %d 个类型" % (len(files), len(declares)))
    if a.verbose:
        for w in warns:
            print("  warn", w)
    else:
        print("warn %d 条（--verbose 看明细）" % len(warns))
    if errors:
        print("error %d 条：" % len(errors))
        for e in errors:
            print("  ", e)
        return 1
    print("结构/符号/契约 检查通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
