// The Mac app's page view (WebKit), with no window: loads the app's page and asks for one change, as a click there does.
// Prints the answer's status and body. Run by test_mac_window.py, on CI's Mac.
import WebKit

final class Page: NSObject, WKNavigationDelegate {
    func webView(_ web: WKWebView, didFinish navigation: WKNavigation!) {
        let js = "const r = await fetch('/api/limits', { method: 'POST', body: JSON.stringify({ switch: 'fence', lifted: true }) }); return r.status + ' ' + await r.text()"
        web.callAsyncJavaScript(js, arguments: [:], in: nil, in: .page) { result in
            switch result {
            case .success(let said): print(said); exit(0)
            case .failure(let error): print("failed: \(error)"); exit(1)
            }
        }
    }
    func webView(_ web: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { print("failed: \(error)"); exit(1) }
}
let config = WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
let page = Page(), web = WKWebView(frame: .init(x: 0, y: 0, width: 900, height: 600), configuration: config)
web.navigationDelegate = page
web.load(URLRequest(url: URL(string: CommandLine.arguments[1])!))
RunLoop.main.run(until: Date(timeIntervalSinceNow: 60))
print("failed: no answer in a minute")
exit(1)
