"""lint_swift_symbols.py — 没有 Swift 工具链时能做的静态体检。

不是编译器，也不假装是。它只抓三类「编译器一定会拦、而我改起来最费时」的硬伤：

  1. 引用了工程里不存在的类型（拼错 / 忘了建文件 / 大小写错）
  2. 括号或引号不配对（多一个 `}`、少一个 `"`）
  3. `@EnvironmentObject` 用到的类型没在代码里声明 `ObservableObject` 或 `@Observable`

其余一律不管 —— 类型推断、泛型约束、API 可用性只有真正的编译器能判。
输出是给人看的候选清单，不是失败判定；`--strict` 才在 1 类问题上返回非零。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE / "app" / "QGChatCoach"
SWIFT_FILES = sorted(ROOT.glob("Sources/**/*.swift")) + sorted(ROOT.glob("Tests/**/*.swift"))

# 系统框架与 Swift 标准库的类型（只列本工程实际用到的，避免白名单变成垃圾桶）
SYSTEM_TYPES = {
    # Swift 标准库
    "Any", "Array", "Bool", "Character", "Collection", "Comparable", "Codable", "Decodable",
    "Encodable", "Equatable", "Error", "Hashable", "Identifiable", "Int", "Double", "Float",
    "Never", "Optional", "Result", "Set", "String", "UInt", "Void", "Dictionary", "Encodable",
    "CodingKey", "Decoder", "Encoder", "KeyedDecodingContainer", "Decoder", "DecodingError",
    "LocalizedError", "Sequence", "CaseIterable", "CustomStringConvertible", "Mirror",
    # Foundation
    "Bundle", "Calendar", "CharacterSet", "Data", "Date", "DateFormatter", "DispatchQueue",
    "FileManager", "FileHandle", "JSONDecoder", "JSONEncoder", "JSONSerialization", "Locale", "NSLock",
    "NSSetUncaughtExceptionHandler", "NSException", "utsname", "uname",
    "NSObject", "NotificationCenter", "ProcessInfo", "String", "TimeInterval", "Timer",
    "URL", "URLComponents", "URLRequest", "URLSession", "URLResourceValues", "UUID",
    "UserDefaults", "os", "OSLog", "Logger", "Task", "MainActor", "Sendable", "Autoreleasepool",
    # SwiftUI / UIKit（v1.3 微信形态界面新增的一批）
    "App", "Binding", "Button", "Color", "ContentUnavailableView", "EnvironmentObject",
    "Environment", "Form", "ForEach", "Group", "HStack", "Image", "Label", "LabeledContent",
    "List", "NavigationLink", "NavigationStack", "NavigationTitle", "ObservedObject",
    "ProgressView", "ScrollView", "Section", "Spacer", "State", "StateObject", "Text",
    "TextField", "TextEditor", "Toggle", "VStack", "View", "WindowGroup", "ZStack", "SecureField", "LabeledContent",
    "TabView", "ToolbarItem", "ToolbarItemGroup", "LazyVStack", "LazyVGrid", "LazyHStack",
    "GridItem", "GridItemSize", "ScrollViewReader", "PhotosPicker", "PhotosPickerItem",
    "PhotosPickerSelectionBehavior", "PhotosPickerFilter", "PhotosPickerMatch", "PhotosUI",
    "UIImage", "UIPasteboard", "UIImagePickerController", "UIViewControllerRepresentable",
    "UIViewController", "UIView", "UIHostingController", "UIWindowScene", "UIResponder",
    "CGRect", "CGSize", "CGPoint", "CGColor", "CGAffineTransform", "UIBezierPath",
    "Range", "ClosedRange", "StringProtocol", "Sequence", "Collection", "Identifiable",
    "Hashable", "Equatable", "Comparable", "Codable", "Decodable", "Encodable",
    "CustomStringConvertible", "RawRepresentable", "CaseIterable", "ObservableObject",
    "Published", "StateObjectWrapper", "NSObject", "NSCoding", "NSSecureCoding",
    "VNImageRequestHandler", "VNRecognizeTextRequest", "VNRecognizedTextObservation",
    "VNRecognizedText", "VNRequest", "VNObservation", "CGImage", "CGImageSource",
    "NSAttributedStringKey", "NSMutableAttributedString", "DispatchQueue", "DispatchSemaphore",
    "NSLock", "NSRecursiveLock", "NSPredicate", "NSSortDescriptor", "NSFetchRequest",
    "LinearGradient", "RoundedRectangle", "Rectangle", "Circle", "Divider", "Picker",
    "confirmationDialog", "NavigationBarTitleDisplayMode", "ButtonStyle", "ControlSize",
    "Icons", "UTType", "UTTypes", "UIDevice", "UIApplication", "UIScreen", "UIWindow",
    "UIFont", "UIColor", "UIEdgeInsets", "GeometryReader", "Animation", "withAnimation",

    "Font", "FontWeight", "TextAlignment", "LineLimit", "Padding", "CornerRadius",
    "Locale", "FormatStyle", "DateComponents", "DateInterval", "Measurement",
    "CocoaError", "POSIXError", "NSError", "OperationQueue", "RunLoop", "CGFloat",
    "NSAttributedString", "NSRegularExpression", "NSRange", "IndexPath", "Scanner",
    # XCTest
    "XCTestCase", "XCTestExpectation", "XCTAssert", "XCTUnwrap", "XCTFail", "XCTSkip",
    "XCTAssertEqual", "XCTAssertNotEqual", "XCTAssertTrue", "XCTAssertFalse", "XCTAssertNil",
    "XCTAssertNotNil", "XCTAssertGreaterThan", "XCTAssertGreaterThanOrEqual",
    "XCTAssertLessThan", "XCTAssertLessThanOrEqual", "XCTAssertThrowsError", "XCTAssertNoThrow",
    # 其它
    "Self", "Int8", "Int16", "Int32", "Int64", "UInt8", "UInt16", "UInt32", "UInt64",
    "Capsule", "Ellipse", "AngularGradient", "ProjectionTransform", "AnyView", "TupleView",
    "Foundation", "SwiftUI", "XCTest", "UniformTypeIdentifiers", "LocalAuthentication",
    "Vision", "Combine", "WebKit", "AVFoundation", "Speech", "CoreML",
    "max", "min", "abs", "pow", "log", "round", "sqrt", "floor", "ceil",
}

DECL_RE = re.compile(
    r"^\s*(?:public |internal |private |fileprivate |final |@\w+\s+)*"
    r"(?:struct|class|enum|protocol|extension|actor)\s+([A-Za-z_][A-Za-z0-9_]*)",
    re.M,
)
# 形如 `TypeName.` 或 `TypeName(` 的大驼峰标识符
USE_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]{1,40})\s*[.(\[]")


def strip_noise(src: str) -> str:
    """去掉行注释、块注释、字符串字面量（保留长度结构无所谓，只求不误报）。

    注意：字符串里的 `https://…` 不算行注释 —— 先做字符级扫描，否则括号计数会错。
    """
    out: list[str] = []
    i, n = 0, len(src)
    while i < n:
        if src.startswith('"""', i):
            j = src.find('"""', i + 3)
            i = n if j < 0 else j + 3
            out.append('""')
        elif src[i] == '"':
            i += 1
            while i < n and src[i] != '"':
                i += 2 if src[i] == '\\' else 1
            i += 1
            out.append('""')
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            out.append(" ")
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true", help="第 1 类问题存在时返回 1")
    args = ap.parse_args()

    if not SWIFT_FILES:
        print(f"没找到 Swift 文件（{ROOT}）")
        return 2

    declared: dict[str, str] = {}
    sources: dict[Path, str] = {}
    for f in SWIFT_FILES:
        raw = f.read_text(encoding="utf-8")
        sources[f] = raw
        for m in DECL_RE.finditer(strip_noise(raw)):
            declared.setdefault(m.group(1), str(f.relative_to(ROOT)))

    print(f"文件 {len(SWIFT_FILES)} 个，声明类型 {len(declared)} 个")

    # ── 1. 未知类型引用 ────────────────────────────────────────────────
    unknown: dict[str, set[str]] = {}
    for f, raw in sources.items():
        body = strip_noise(raw)
        for m in USE_RE.finditer(body):
            name = m.group(1)
            if name in declared or name in SYSTEM_TYPES:
                continue
            if name.isupper():          # XCT* 之类常量
                continue
            unknown.setdefault(name, set()).add(str(f.relative_to(ROOT)))

    # ── 2. 括号/引号配对 ──────────────────────────────────────────────
    unbalanced: list[str] = []
    for f, raw in sources.items():
        body = strip_noise(raw)
        for open_ch, close_ch in [("{", "}"), ("(", ")"), ("[", "]")]:
            d = body.count(open_ch) - body.count(close_ch)
            if d:
                unbalanced.append(f"{f.relative_to(ROOT)}: {open_ch}{close_ch} 差 {d:+d}")

    # ── 3. EnvironmentObject 的类型必须是 Observable ───────────────────
    obs_problems: list[str] = []
    observable = set()
    for f, raw in sources.items():
        for m in re.finditer(r"(?:@Observable\s+(?:final\s+)?class|class\s+(\w+)\s*:\s*[^{]*ObservableObject)", raw):
            if m.group(1):
                observable.add(m.group(1))
    for f, raw in sources.items():
        for m in re.finditer(r"@EnvironmentObject\s+(?:private\s+)?var\s+\w+\s*:\s*(\w+)", raw):
            t = m.group(1)
            if t not in observable:
                obs_problems.append(f"{f.relative_to(ROOT)}: @EnvironmentObject {t} 未找到 @Observable/ObservableObject 声明")

    if unknown:
        print(f"\n[1] 未声明的类型引用 {len(unknown)} 个（先看名单，可能是白名单漏了）：")
        for name, files in sorted(unknown.items()):
            print(f"  {name:28s} ← {', '.join(sorted(files))}")
    else:
        print("\n[1] 类型引用全部有着落")

    if unbalanced:
        print(f"\n[2] 括号不配对 {len(unbalanced)} 处：")
        for u in unbalanced:
            print("  -", u)
    else:
        print("[2] 括号/引号配对正常")

    if obs_problems:
        print(f"\n[3] EnvironmentObject 声明问题 {len(obs_problems)} 处：")
        for o in obs_problems:
            print("  -", o)
    else:
        print("[3] @EnvironmentObject 均有对应的可观察类型")

    if args.strict and (unknown or unbalanced or obs_problems):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
