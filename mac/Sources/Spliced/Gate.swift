import Foundation

/// Which folders this copy of the app opens. Spliced as it comes opens any, and asks nobody: `keeps` is false and none of this runs.
/// A copy whose Info.plist says SplicedKeepsProjects looks after the projects itself: "Open Folder…" is left out, and every way in
/// asks the engine first (`spliced projects check`, whose answer is a plug-in's, plugins.may_open). Only a clear yes opens: an engine
/// that is missing, fails, takes too long or answers something else is a no.
enum Gate {
    static let keeps = on(Bundle.main.object(forInfoDictionaryKey: "SplicedKeepsProjects"))

    /// The key counts as on unless it is missing or a plain false: "YES" written as text is somebody's yes too.
    static func on(_ key: Any?) -> Bool {
        guard let key else { return false }
        return CFGetTypeID(key as CFTypeRef) != CFBooleanGetTypeID() || (key as? Bool) != false
    }

    struct No: Equatable { let title: String, said: String, instead: URL?, label: String }

    static let unsaid = No(title: "", said: "Spliced couldn't tell whether this folder may be opened, so it wasn't. Nothing has been changed. Try again. If it says this again, "
                           + "quit Spliced and open it, or choose the engine built into the app in Settings.", instead: nil, label: "")

    private struct Checked: Decodable { let ok: Bool, title: String?, said: String?, instead: String?, label: String? }
    private struct Place: Decodable { let folder: String?, error: String? }

    /// Seconds an answer may take. The engine is made ready first, so this is only for the question.
    static var limit: TimeInterval = 8

    /// Why a folder isn't opened, or nil when it is.
    static func why(_ cmd: URL?, _ folder: URL) -> No? {
        guard let cmd else { return unsaid }
        prepare(cmd)
        guard let r = try? Engine.run(cmd, ["projects", "check", folder.path, "--json"], limit: limit), r.status == 0, let c: Checked = last(r.output) else { return unsaid }
        if c.ok { return nil }
        return No(title: c.title ?? "", said: c.said.flatMap { $0.isEmpty ? nil : $0 } ?? unsaid.said, instead: c.instead.map { URL(fileURLWithPath: $0) }, label: c.label ?? "")
    }

    enum Button: Equatable { case other, close, finder }

    /// What the refusal offers, in order: the other project when there is one, a way out, and the folder in Finder (to move it, say).
    static func buttons(_ no: No, there: Bool) -> [(does: Button, title: String)] {
        (no.instead == nil ? [(.close, "OK")] : [(.other, no.label.isEmpty ? "Open the Other One" : no.label), (.close, "Cancel")]) + (there ? [(.finder, "Show in Finder")] : [])
    }

    /// The folder a new project of this name gets: the engine's answer (projects.place_for), the one place that knows where they go.
    /// An engine from before it was asked can't say: then it is ~/Spliced, unless this copy keeps the projects, which needs the answer.
    static func place(_ cmd: URL, _ name: String) -> (folder: URL?, why: String) {
        prepare(cmd)
        if let r = try? Engine.run(cmd, ["projects", "place", name, "--json"], limit: limit), r.status == 0, let p: Place = last(r.output), p.folder != nil || p.error != nil {
            return (p.folder.map { URL(fileURLWithPath: $0, isDirectory: true) }, p.error ?? "")
        }
        if keeps { return (nil, "Spliced couldn't tell where the new workspace goes, so none was made. Try again, or choose the engine built into the app in Settings.") }
        let home = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Spliced", isDirectory: true)
        let free = (1..<100).lazy.map { n in home.appendingPathComponent(n == 1 ? String(name.prefix(60)) : "\(name.prefix(60)) \(n)", isDirectory: true) }
            .first { !FileManager.default.fileExists(atPath: $0.path) }
        return (free, free == nil ? "There are too many workspaces called \(name)." : "")
    }

    private static let line = DispatchQueue(label: "video.spliced.gate")
    private static var ready: Set<URL> = []

    /// The first run of an engine may fetch a Python, which takes as long as it takes and must not be cut off by the question's limit.
    /// No plug-in is loaded for it, so nothing of a host's can hold it up.
    private static func prepare(_ cmd: URL) {
        line.sync {
            if ready.contains(cmd) { return }
            if (try? Engine.run(cmd, ["--version"], limit: 300, adding: ["SPLICED_NO_PLUGINS": "1"]))?.status == 0 { ready.insert(cmd) }
        }
    }

    /// The answer is the last line: the engine may say something else before it.
    private static func last<T: Decodable>(_ output: String) -> T? {
        output.split(separator: "\n").last.flatMap { try? JSONDecoder().decode(T.self, from: Data($0.utf8)) }
    }
}
