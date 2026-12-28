// A small app with a window. Told to (SIGUSR1), it closes the window and gives up its Dock icon, in one of several ways.
import AppKit

let id = Bundle.main.bundleIdentifier!
let notes = FileManager.default.homeDirectoryForCurrentUser.path + "/dock/notes.txt"
let steps = CommandLine.arguments.count > 1 ? CommandLine.arguments[1].split(separator: "+").map(String.init) : []

func note(_ text: String) {
    if let h = FileHandle(forWritingAtPath: notes) { h.seekToEndOfFile(); h.write((text + "\n").data(using: .utf8)!); h.closeFile() }
}
func name(_ app: NSRunningApplication?) -> String { app?.localizedName ?? "none" }

final class Delegate: NSObject, NSApplicationDelegate {
    var window: NSWindow!, item: NSStatusItem!, before: NSRunningApplication?, observer: Any?, told: DispatchSourceSignal?

    func remember(_ app: NSRunningApplication?) {
        if let app = app, app != NSRunningApplication.current, app.activationPolicy == .regular, !app.isTerminated { before = app }
    }
    func applicationDidFinishLaunching(_ n: Notification) {
        remember(NSWorkspace.shared.frontmostApplication)
        observer = NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { [unowned self] n in
            self.remember(n.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication)
        }
        item = NSStatusBar.system.statusItem(withLength: 24); item.button?.title = "D"
        window = NSWindow(contentRect: NSRect(x: 300, y: 300, width: 500, height: 300), styleMask: [.titled, .closable, .resizable, .miniaturizable], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false; window.title = "Dock trial"
        NSApp.activate(ignoringOtherApps: true)
        window.makeKeyAndOrderFront(nil)
        note("  started, parent \(getppid()), before: \(name(before))")
        signal(SIGUSR1, SIG_IGN)
        told = DispatchSource.makeSignalSource(signal: SIGUSR1, queue: .main)
        told!.setEventHandler { [unowned self] in
            note("  closing, active \(NSApp.isActive), before: \(name(self.before)) hidden \(self.before?.isHidden ?? false) ended \(self.before?.isTerminated ?? false)")
            self.window.orderOut(nil)
            DispatchQueue.main.async { self.leave() }
        }
        told!.resume()
    }
    func target() -> NSRunningApplication? {
        if let app = before, !app.isTerminated, !app.isHidden, app.activationPolicy == .regular { return app }
        return NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.finder").first
    }
    func leave() {
        for step in steps {
            var said = "ok"
            switch step {
            case "policy": said = "\(NSApp.setActivationPolicy(.accessory))"
            case "yield": if #available(macOS 14.0, *), let to = target() { NSApp.yieldActivation(to: to); said = name(to) }
            case "activate": if let to = target() { said = "\(to.activate(options: [])) \(name(to))" }
            case "deactivate": NSApp.deactivate()
            default: said = "unknown"
            }
            note("    \(step): \(said), active \(NSApp.isActive)")
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { note("    later: active \(NSApp.isActive), policy \(NSApp.activationPolicy().rawValue)") }
    }
}
// "handoff": what launchd started only asks macOS to open the app, as a person does, and ends.
if steps.first == "handoff" || steps.first == "quiet" {
    let how = NSWorkspace.OpenConfiguration()
    how.arguments = [steps.dropFirst().joined(separator: "+")]
    how.activates = steps.first == "handoff"
    how.createsNewApplicationInstance = true
    let began = Date()
    NSWorkspace.shared.openApplication(at: Bundle.main.bundleURL, configuration: how) { opened, error in
        note("  handed off to \(opened?.processIdentifier ?? -1) after \(Int(Date().timeIntervalSince(began) * 1000)) ms, error \(error.map { "\($0)" } ?? "none")")
        exit(0)
    }
    RunLoop.main.run(until: Date().addingTimeInterval(20))
    note("  no answer"); exit(1)
}
let app = NSApplication.shared
let delegate = Delegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
