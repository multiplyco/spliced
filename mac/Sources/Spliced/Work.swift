import Foundation

/// Something the engine takes a moment for (saying whether a folder opens, making a workspace), done beside the app and never on its
/// main thread: the windows go on answering, and a person who waits is told what for.
enum Work {
    /// Show that something is going on, in these words; what it returns takes that away again. The app's is a small panel (Waiting).
    static var show: (String) -> () -> Void = { _ in {} }

    /// Do `work` in the background, then `then` on the main thread with what came of it. Called on the main thread. `say` shows only
    /// when it takes longer than a moment.
    static func start<T>(_ say: String, after moment: TimeInterval = 0.5, _ work: @escaping () -> T, then: @escaping (T) -> Void) {
        var hide: (() -> Void)?, over = false
        DispatchQueue.main.asyncAfter(deadline: .now() + moment) { if !over { hide = show(say) } }
        DispatchQueue.global(qos: .userInitiated).async {
            let got = work()
            DispatchQueue.main.async { over = true; hide?(); then(got) }
        }
    }

    /// Seconds `spliced init` may take. It copies a few small files.
    static var limit: TimeInterval = 60

    /// Make this folder a project: nil when it is one now, or why it isn't.
    static func make(_ cmd: URL, _ folder: URL) -> String? {
        Gate.prepare(cmd)
        do {
            let r = try Engine.run(cmd, ["init", folder.path], limit: limit)
            if r.status == 0 && FileManager.default.fileExists(atPath: folder.appendingPathComponent("spliced.json").path) { return nil }
            return r.output.isEmpty ? "Spliced's engine stopped without saying why. Try again." : r.output
        } catch { return error.localizedDescription }
    }

    /// Make a new project of this name, in the folder the engine gives it: that folder, or why there is none. One that couldn't be
    /// made takes its folder with it, unless something is in it already.
    static func new(_ cmd: URL, _ name: String) -> (folder: URL?, why: String) {
        let place = Gate.place(cmd, name)
        guard let url = place.folder else { return place }
        do { try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true) } catch { return (nil, error.localizedDescription) }
        guard let why = make(cmd, url) else { return (url, "") }
        rmdir(url.path)
        return (nil, why)
    }
}
