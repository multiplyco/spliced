import AppKit

/// The small panel that says what the app is waiting for (Work.show). It takes no clicks and no keys from anything else.
enum Waiting {
    static func show(_ say: String) -> () -> Void {
        let p = panel(say)
        p.center()
        p.orderFront(nil)
        NSAccessibility.post(element: p, notification: .announcementRequested, userInfo: [.announcement: say, .priority: NSAccessibilityPriorityLevel.high.rawValue])
        return { p.close() }
    }

    static func panel(_ say: String) -> NSPanel {
        let spin = NSProgressIndicator()
        spin.style = .spinning
        spin.controlSize = .small
        spin.startAnimation(nil)
        let words = NSTextField(labelWithString: say)
        words.lineBreakMode = .byTruncatingMiddle   // (a folder's name can be as long as it likes)
        words.widthAnchor.constraint(lessThanOrEqualToConstant: 360).isActive = true
        let row = NSStackView(views: [spin, words])
        row.spacing = 10
        row.edgeInsets = NSEdgeInsets(top: 18, left: 20, bottom: 18, right: 24)
        let p = NSPanel(contentRect: NSRect(origin: .zero, size: row.fittingSize), styleMask: [.titled, .fullSizeContentView, .nonactivatingPanel], backing: .buffered, defer: false)
        p.titleVisibility = .hidden
        p.titlebarAppearsTransparent = true
        p.isReleasedWhenClosed = false
        p.becomesKeyOnlyIfNeeded = true
        p.contentView = row
        return p
    }
}
