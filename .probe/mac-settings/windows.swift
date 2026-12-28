import AppKit
import ApplicationServices

// windows BUNDLE: number and place of each window of that program, the frontmost first.
// windows --rows BUNDLE: every element in its windows with its place.
let arguments = CommandLine.arguments
guard arguments.count > 1,
      let app = NSRunningApplication.runningApplications(withBundleIdentifier: arguments[arguments.count - 1]).first
else {
    exit(1)
}
if arguments.count == 2 {
    let options: CGWindowListOption = [.optionOnScreenOnly, .excludeDesktopElements]
    let list = CGWindowListCopyWindowInfo(options, kCGNullWindowID) as? [[String: Any]] ?? []
    for window in list {
        let owner = window[kCGWindowOwnerPID as String] as? Int ?? 0
        let layer = window[kCGWindowLayer as String] as? Int ?? -1
        let number = window[kCGWindowNumber as String] as? Int ?? 0
        let bounds = window[kCGWindowBounds as String] as? [String: Double] ?? [:]
        let width = bounds["Width"] ?? 0
        let height = bounds["Height"] ?? 0
        if owner == Int(app.processIdentifier) && layer == 0 && width > 300 && height > 250 {
            print(number, bounds["X"] ?? 0, bounds["Y"] ?? 0, width, height)
        }
    }
    exit(0)
}
print("may read other programs:", AXIsProcessTrusted())
func value(_ element: AXUIElement, _ name: String) -> CFTypeRef? {
    var result: CFTypeRef?
    return AXUIElementCopyAttributeValue(element, name as CFString, &result) == .success ? result : nil
}
func place(_ element: AXUIElement) -> CGRect {
    var origin = CGPoint.zero
    var size = CGSize.zero
    if let raw = value(element, kAXPositionAttribute) { AXValueGetValue(raw as! AXValue, .cgPoint, &origin) }
    if let raw = value(element, kAXSizeAttribute) { AXValueGetValue(raw as! AXValue, .cgSize, &size) }
    return CGRect(origin: origin, size: size)
}
var printed = 0
func walk(_ element: AXUIElement, _ depth: Int) {
    if depth > 16 || printed > 500 { return }
    let role = value(element, kAXRoleAttribute) as? String ?? ""
    let text = (value(element, kAXValueAttribute) as? String) ?? (value(element, kAXTitleAttribute) as? String)
        ?? (value(element, kAXDescriptionAttribute) as? String) ?? ""
    let at = place(element)
    print(String(repeating: " ", count: depth), role, "x", at.minX, "y", at.minY, "w", at.width, "h", at.height, "|", text)
    printed += 1
    for child in value(element, kAXChildrenAttribute) as? [AXUIElement] ?? [] { walk(child, depth + 1) }
}
let root = AXUIElementCreateApplication(app.processIdentifier)
for window in value(root, kAXWindowsAttribute) as? [AXUIElement] ?? [] { walk(window, 0) }
