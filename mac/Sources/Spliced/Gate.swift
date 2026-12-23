import Foundation

/// Which folders this copy of the app opens. Spliced as it comes opens any, and asks nobody: `keeps` is false and none of this runs.
/// A copy whose Info.plist says SplicedKeepsProjects looks after the projects itself: "Open Folder…" is left out, and every way in
/// asks the engine first (`spliced projects check`, whose answer is a plug-in's, plugins.may_open). The engine asks again as
/// it starts, so an answer that can't be read here opens nothing that it wouldn't.
enum Gate {
    static let keeps = Bundle.main.object(forInfoDictionaryKey: "SplicedKeepsProjects") as? Bool ?? false

    struct No: Equatable { let title: String, said: String, instead: URL?, label: String }

    private struct Checked: Decodable { let ok: Bool, title: String?, said: String?, instead: String?, label: String? }
    private struct Place: Decodable { let folder: String?, error: String? }

    /// Why a folder isn't opened, or nil when it is.
    static func why(_ cmd: URL, _ folder: URL) -> No? {
        guard let r = try? Engine.run(cmd, ["projects", "check", folder.path, "--json"]), let c: Checked = last(r.output), !c.ok else { return nil }
        return No(title: c.title ?? "", said: c.said ?? "", instead: c.instead.map { URL(fileURLWithPath: $0) }, label: c.label ?? "")
    }

    /// The folder a new project of this name gets: the engine's answer (projects.place_for), the one place that knows where they go.
    static func place(_ cmd: URL, _ name: String) -> (folder: URL?, why: String) {
        guard let r = try? Engine.run(cmd, ["projects", "place", name, "--json"]), let p: Place = last(r.output) else {
            return (nil, "The spliced command this app runs didn't say where new workspaces go. It may be older than the app: update it, or choose the one built into the app in Settings.")
        }
        return (p.folder.map { URL(fileURLWithPath: $0, isDirectory: true) }, p.error ?? "")
    }

    /// The answer is the last line: the engine may say something else before it.
    private static func last<T: Decodable>(_ output: String) -> T? {
        output.split(separator: "\n").last.flatMap { try? JSONDecoder().decode(T.self, from: Data($0.utf8)) }
    }
}
