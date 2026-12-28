// Looks at the desktop from outside: the app in front, the Dock's icons, what TextEdit has, and a key press.
import AppKit
import ApplicationServices

let a = CommandLine.arguments
func attribute(_ e: AXUIElement, _ n: String) -> AnyObject? {
    var v: AnyObject?
    return AXUIElementCopyAttributeValue(e, n as CFString, &v) == .success ? v : nil
}
func children(_ e: AXUIElement) -> [AXUIElement] { (attribute(e, kAXChildrenAttribute) as? [AXUIElement]) ?? [] }
func running(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first }
func element(_ id: String) -> AXUIElement? { running(id).map { AXUIElementCreateApplication($0.processIdentifier) } }
func area(_ e: AXUIElement, _ depth: Int) -> String? {
    if attribute(e, kAXRoleAttribute) as? String == kAXTextAreaRole { return attribute(e, kAXValueAttribute) as? String ?? "" }
    if depth == 0 { return nil }
    for c in children(e) { if let t = area(c, depth - 1) { return t } }
    return nil
}
switch a[1] {
case "front": print(NSWorkspace.shared.frontmostApplication?.localizedName ?? "none")
case "dock":
    guard let dock = element("com.apple.dock") else { print("no dock"); exit(1) }
    print(children(dock).flatMap(children).map { (attribute($0, kAXTitleAttribute) as? String) ?? "" }.filter { !$0.isEmpty }.joined(separator: ", "))
case "text":
    guard let e = element(a[2]) else { print("not running"); exit(1) }
    print("[" + (area(e, 6) ?? "no text") + "]")
case "hide": print(running(a[2])?.hide() ?? false)
case "full":
    guard let e = element(a[2]), let w = (attribute(e, kAXWindowsAttribute) as? [AXUIElement])?.first else { print("no window"); exit(1) }
    print(AXUIElementSetAttributeValue(w, "AXFullScreen" as CFString, a[3] == "on" ? kCFBooleanTrue : kCFBooleanFalse).rawValue)
case "type":
    for down in [true, false] {
        let e = CGEvent(keyboardEventSource: nil, virtualKey: 7, keyDown: down)!
        e.flags = []; e.post(tap: .cghidEventTap); usleep(40_000)
    }
    usleep(300_000)
default: exit(2)
}
