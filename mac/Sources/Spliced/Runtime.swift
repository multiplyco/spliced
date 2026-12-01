import AppKit
import SwiftUI

/// What Spliced needs on this Mac to make films, got once into its own folder: a Python (the bundled `spliced` command
/// has uv fetch one when the Mac has none), then `spliced runtime install`: Node.js 22, HyperFrames and its Chrome, and
/// ffmpeg when the Mac has none. The engine does the work and says how it goes, a line of JSON at a time
/// (spliced/runtime.py); this shows it in the "Getting Spliced ready" window, with a sentence and a retry when a step
/// fails. Nothing global changes: no Homebrew, no shell profile.
final class Runtime: ObservableObject {
    static let shared = Runtime()

    struct Step: Identifiable, Equatable {
        let id: String
        let label: String
        var state = "waiting"    // waiting | working | done | skipped | failed
        var detail = ""
        var fraction: Double?
    }
    enum Phase: Equatable { case idle, checking, working, ready, failed(String) }

    @Published private(set) var steps: [Step] = [Step(id: "python", label: "Python")]
    @Published private(set) var phase: Phase = .idle

    /// Spliced's own folder: SPLICED_SUPPORT_DIR, or ~/Library/Application Support/Spliced (the engine reads the same).
    static var supportDir: URL {
        let env = ProcessInfo.processInfo.environment
        if let named = env["SPLICED_SUPPORT_DIR"], !named.isEmpty {
            return URL(fileURLWithPath: (named as NSString).expandingTildeInPath)
        }
        let home = env["HOME"] ?? NSHomeDirectory()
        return URL(fileURLWithPath: home).appendingPathComponent("Library/Application Support/Spliced")
    }
    static var bin: URL { supportDir.appendingPathComponent("runtime/bin") }

    var current: Step? { steps.first { $0.state == "working" || $0.state == "failed" } }
    var position: Int { (current.flatMap { c in steps.firstIndex { $0.id == c.id } } ?? 0) + 1 }

    /// Ask the engine what is missing; when something is, `needed` is called (show the window) and it is installed.
    /// `finished` is called once everything is here, or the person goes on without it.
    func check(needed: @escaping () -> Void, finished: @escaping () -> Void) {
        guard phase != .checking, phase != .working else { return }
        DispatchQueue.main.async { self.phase = .checking }
        // a first run on a Mac with no Python spends a while fetching one: show the window if the answer is slow
        var shown = false
        let slow = DispatchWorkItem { shown = true; self.mark("python", state: "working", detail: "Fetching Python, once (about 20 MB)"); needed() }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5, execute: slow)
        DispatchQueue.global(qos: .userInitiated).async {
            let status = Runtime.status()
            DispatchQueue.main.async {
                slow.cancel()
                guard let status else {
                    self.mark("python", state: "failed", detail: "Spliced couldn't start its engine. It needs Python 3.10 or newer: uv fetches one when there is none, and that didn't work. Check the internet connection and try again.")
                    self.phase = .failed(self.steps[0].detail)
                    if !shown { needed() }
                    return
                }
                self.mark("python", state: shown ? "done" : "skipped", detail: "")
                if status.ready {
                    self.phase = .ready
                    finished()
                    return
                }
                if !shown { needed() }
                self.install(finished: finished)
            }
        }
    }

    /// Try Again: from the start when the engine itself didn't run, else from the step that failed.
    func retry(finished: @escaping () -> Void) {
        if steps.first?.state == "failed" {
            steps[0].state = "waiting"
            phase = .idle
            check(needed: {}, finished: finished)
        } else {
            install(finished: finished)
        }
    }

    /// Check everything again and fetch what is missing (Spliced, Get Spliced Ready…).
    func again(finished: @escaping () -> Void) {
        guard phase != .checking, phase != .working else { return }
        phase = .idle
        steps = [Step(id: "python", label: "Python")]
        check(needed: {}, finished: { [weak self] in
            // all here already: show each part as checked, rather than an empty window
            if self?.steps.count == 1 { self?.install(finished: finished) } else { finished() }
        })
    }

    /// `spliced runtime --json`: (ready, the parts). nil when the engine couldn't run at all.
    private static func status() -> (ready: Bool, parts: [[String: Any]])? {
        guard let cmd = Engine.command, let r = try? Engine.run(cmd, ["runtime", "--json"]), r.status == 0,
              let start = r.output.firstIndex(of: "{"),
              let obj = try? JSONSerialization.jsonObject(with: Data(r.output[start...].utf8)) as? [String: Any] else { return nil }
        return ((obj["ready"] as? Bool) ?? false, (obj["parts"] as? [[String: Any]]) ?? [])
    }

    /// `spliced runtime install --json`, read as it goes.
    func install(finished: @escaping () -> Void) {
        guard let cmd = Engine.command else { return }
        phase = .working
        steps = [steps[0]] + Runtime.names.map { Step(id: $0.0, label: $0.1) }
        let p = Process()
        p.executableURL = cmd
        p.arguments = ["runtime", "install", "--json"]
        p.environment = Engine.environment
        let out = Pipe()
        p.standardOutput = out
        p.standardError = FileHandle.nullDevice
        p.standardInput = FileHandle.nullDevice
        var buffer = Data()
        var ended = false
        out.fileHandleForReading.readabilityHandler = { [weak self] h in
            let d = h.availableData
            guard let self, !d.isEmpty else { return }
            buffer.append(d)
            while let nl = buffer.firstIndex(of: 0x0A) {
                let line = buffer[buffer.startIndex..<nl]
                buffer.removeSubrange(buffer.startIndex...nl)
                guard let e = try? JSONSerialization.jsonObject(with: line) as? [String: Any] else { continue }
                DispatchQueue.main.async { if self.handle(e, finished: finished) { ended = true } }
            }
        }
        p.terminationHandler = { [weak self] proc in
            out.fileHandleForReading.readabilityHandler = nil
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) {
                guard let self, !ended else { return }
                let why = "Spliced stopped while getting ready (exit \(proc.terminationStatus)). Try again; Spliced, Show Server Log has more when a project is open."
                self.phase = .failed(why)
            }
        }
        do { try p.run() } catch { phase = .failed("Spliced couldn't start its engine: \(error.localizedDescription)") }
    }

    private static let names = [("node", "Node.js"), ("hyperframes", "HyperFrames"), ("chrome", "Chrome for rendering"), ("ffmpeg", "ffmpeg")]

    /// One line from the engine. True on its last line.
    private func handle(_ e: [String: Any], finished: @escaping () -> Void) -> Bool {
        let id = e["id"] as? String ?? ""
        switch e["event"] as? String {
        case "step":
            mark(id, state: e["state"] as? String ?? "working", detail: e["detail"] as? String ?? "", label: e["label"] as? String)
        case "progress":
            if let i = steps.firstIndex(where: { $0.id == id }) { steps[i].fraction = e["fraction"] as? Double }
        case "end":
            if (e["ok"] as? Bool) == true {
                phase = .ready
                finished()
            } else {
                phase = .failed((e["error"] as? String) ?? "Something went wrong.")
            }
            return true
        default: break
        }
        return false
    }

    private func mark(_ id: String, state: String, detail: String, label: String? = nil) {
        if let i = steps.firstIndex(where: { $0.id == id }) {
            steps[i].state = state
            steps[i].detail = detail
            if state != "working" { steps[i].fraction = nil }
        } else {
            steps.append(Step(id: id, label: label ?? id, state: state, detail: detail))
        }
    }
}

/// "Getting Spliced ready": shown on the first run, and whenever something Spliced needs has gone missing.
final class ReadyWindowController: NSWindowController {
    convenience init(onContinue: @escaping () -> Void, onRetry: @escaping () -> Void) {
        let win = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 520, height: 400),
                           styleMask: [.titled, .fullSizeContentView], backing: .buffered, defer: false)
        win.titlebarAppearsTransparent = true
        win.titleVisibility = .hidden
        win.isMovableByWindowBackground = true
        win.title = "Getting Spliced ready"
        win.appearance = NSAppearance(named: .darkAqua)
        win.contentView = NSHostingView(rootView: ReadyView(runtime: Runtime.shared, onContinue: onContinue, onRetry: onRetry))
        win.center()
        self.init(window: win)
    }
}

private let ink = Color(red: 0.043, green: 0.043, blue: 0.047)
private let volt = Color(red: 0xDF / 255, green: 1, blue: 0x1A / 255)

struct ReadyView: View {
    @ObservedObject var runtime: Runtime
    let onContinue: () -> Void
    let onRetry: () -> Void

    private var headline: String {
        switch runtime.phase {
        case .ready: return "Spliced is ready"
        case .failed: return "Spliced couldn't get everything ready"
        default:
            guard let c = runtime.current else { return "Getting Spliced ready" }
            let pct = c.fraction.map { " \(Int($0 * 100))%" } ?? ""
            return "Getting Spliced ready: \(c.label) \(runtime.position)/\(runtime.steps.count)\(pct)"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 12) {
                Logo().frame(width: 36, height: 36)
                Text(headline).font(.system(size: 17, weight: .semibold)).foregroundColor(.white)
                    .lineLimit(1).truncationMode(.tail)
            }
            Text("Spliced gets what it needs to make films, once, into its own folder. Nothing else on your Mac changes.")
                .font(.system(size: 12)).foregroundColor(.white.opacity(0.6)).fixedSize(horizontal: false, vertical: true).padding(.top, 10)
            VStack(alignment: .leading, spacing: 9) {
                ForEach(runtime.steps) { s in StepRow(step: s) }
            }
            .padding(.top, 18)
            Spacer(minLength: 12)
            if case .failed(let why) = runtime.phase {
                Text(why).font(.system(size: 12)).foregroundColor(Color(red: 1, green: 0.6, blue: 0.55))
                    .fixedSize(horizontal: false, vertical: true).textSelection(.enabled).padding(.bottom, 12)
            }
            HStack {
                Text((Runtime.supportDir.path as NSString).abbreviatingWithTildeInPath).font(.system(size: 10)).foregroundColor(.white.opacity(0.35))
                    .lineLimit(1).truncationMode(.middle).help("Where Spliced keeps what it gets")
                Spacer()
                switch runtime.phase {
                case .failed:
                    Button("Not Now", action: onContinue).help("Open Spliced without it. Films won't render until it is here; Spliced, Get Spliced Ready tries again")
                    Button("Try Again", action: onRetry).keyboardShortcut(.defaultAction).help("Start again from the step that failed")
                case .ready:
                    Button("Continue", action: onContinue).keyboardShortcut(.defaultAction)
                default:
                    Button("Not Now", action: onContinue).help("Open Spliced without it. Films won't render until it is here")
                }
            }
        }
        .padding(26)
        .frame(width: 520, height: 400)
        .background(ink)
    }
}

private struct StepRow: View {
    let step: Runtime.Step

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Group {
                switch step.state {
                case "working": ProgressView().controlSize(.small).scaleEffect(0.7)
                case "done", "skipped": Image(systemName: "checkmark.circle.fill").foregroundColor(volt)
                case "failed": Image(systemName: "xmark.circle.fill").foregroundColor(Color(red: 1, green: 0.45, blue: 0.4))
                default: Image(systemName: "circle").foregroundColor(.white.opacity(0.3))
                }
            }
            .frame(width: 16, height: 16)
            Text(step.label).font(.system(size: 13, weight: .medium)).foregroundColor(.white.opacity(step.state == "waiting" ? 0.5 : 1))
            Spacer(minLength: 8)
            Text(caption).font(.system(size: 11)).foregroundColor(.white.opacity(0.5)).lineLimit(1).truncationMode(.middle)
        }
    }

    private var caption: String {
        if step.state == "failed" { return "Didn't work" }
        if step.state == "skipped" { return step.id == "python" ? "Here" : "Already here" }
        if let f = step.fraction, step.state == "working" { return "Downloading \(Int(f * 100))%" }
        if step.state == "working" { return step.detail.isEmpty ? "Working" : step.detail }
        if step.state == "done" { return step.id == "python" ? "Fetched" : "Done" }
        return ""
    }
}
