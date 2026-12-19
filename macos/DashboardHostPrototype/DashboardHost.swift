import AppKit
import Foundation
import WebKit

@MainActor
final class DashboardBridge: NSObject, WKScriptMessageHandlerWithReply {
    private let trustedWebRoot: URL
    private let serviceName: String
    private let trustedServiceRequirement: String

    init(webRoot: URL, serviceName: String, trustedServiceRequirement: String) {
        self.trustedWebRoot = webRoot.standardizedFileURL
        self.serviceName = serviceName
        self.trustedServiceRequirement = trustedServiceRequirement
    }

    private func isTrustedLocalPage(_ frameInfo: WKFrameInfo) -> Bool {
        guard let url = frameInfo.request.url, url.isFileURL else { return false }
        let path = url.standardizedFileURL.path
        let root = trustedWebRoot.path.hasSuffix("/") ? trustedWebRoot.path : trustedWebRoot.path + "/"
        return path.hasPrefix(root)
    }

    func userContentController(
        _ userContentController: WKUserContentController,
        didReceive message: WKScriptMessage,
        replyHandler: @escaping (Any?, String?) -> Void
    ) {
        guard message.frameInfo.isMainFrame else {
            replyHandler(nil, "subframe messages are not authorized")
            return
        }
        guard isTrustedLocalPage(message.frameInfo) else {
            replyHandler(nil, "message origin is not an authorized bundled Quantum-AI page")
            return
        }
        guard let body = message.body as? [String: Any],
              Set(body.keys) == ["operation"],
              let operation = body["operation"] as? String else {
            replyHandler(nil, "invalid message schema")
            return
        }
        guard operation == "health" else {
            replyHandler(nil, "operation is not in the native bridge allowlist")
            return
        }

        let connection = NSXPCConnection(machServiceName: serviceName, options: [])
        if #available(macOS 13.0, *) {
            connection.setCodeSigningRequirement(trustedServiceRequirement)
        } else {
            replyHandler(nil, "macOS 13 or newer is required for XPC code-signing enforcement")
            return
        }
        connection.remoteObjectInterface = NSXPCInterface(with: QuantumXPCBrokerProtocol.self)
        connection.resume()

        let proxy = connection.remoteObjectProxyWithErrorHandler { error in
            DispatchQueue.main.async {
                replyHandler(nil, "XPC broker call failed: \(error.localizedDescription)")
                connection.invalidate()
            }
        } as? QuantumXPCBrokerProtocol

        guard let proxy else {
            connection.invalidate()
            replyHandler(nil, "XPC broker proxy unavailable")
            return
        }

        proxy.healthCheck { value in
            DispatchQueue.main.async {
                replyHandler(["status": "ok", "value": value], nil)
                connection.invalidate()
            }
        }
    }
}

@MainActor
final class NavigationGuard: NSObject, WKNavigationDelegate {
    private let trustedWebRoot: URL

    init(webRoot: URL) {
        self.trustedWebRoot = webRoot.standardizedFileURL
    }

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let targetFrame = navigationAction.targetFrame,
              let url = navigationAction.request.url,
              url.isFileURL else {
            decisionHandler(.cancel)
            return
        }

        let path = url.standardizedFileURL.path
        let root = trustedWebRoot.path.hasSuffix("/") ? trustedWebRoot.path : trustedWebRoot.path + "/"
        guard path.hasPrefix(root) else {
            decisionHandler(.cancel)
            return
        }

        // Local subframes may load bundled local assets, but the bridge itself
        // independently rejects all subframe messages.
        _ = targetFrame.isMainFrame
        decisionHandler(.allow)
    }
}

@MainActor
final class DashboardHostApp: NSObject, NSApplicationDelegate, WKNavigationDelegate {
    private let serviceName: String
    private let trustedServiceRequirement: String
    private let webRoot: URL
    private var window: NSWindow?
    private var webView: WKWebView?
    private var bridge: DashboardBridge?
    private var navigationGuard: NavigationGuard?
    private var finished = false

    init(serviceName: String, trustedServiceRequirement: String, webRoot: URL) {
        self.serviceName = serviceName
        self.trustedServiceRequirement = trustedServiceRequirement
        self.webRoot = webRoot.standardizedFileURL
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        let contentController = WKUserContentController()
        let bridge = DashboardBridge(
            webRoot: webRoot,
            serviceName: serviceName,
            trustedServiceRequirement: trustedServiceRequirement
        )
        let navigationGuard = NavigationGuard(webRoot: webRoot)
        self.bridge = bridge
        self.navigationGuard = navigationGuard
        contentController.addScriptMessageHandler(bridge, contentWorld: .page, name: "quantumAI")

        let configuration = WKWebViewConfiguration()
        configuration.userContentController = contentController
        configuration.preferences.javaScriptCanOpenWindowsAutomatically = false

        let webView = WKWebView(frame: NSRect(x: 0, y: 0, width: 1024, height: 720), configuration: configuration)
        webView.navigationDelegate = navigationGuard
        self.webView = webView

        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 1024, height: 720),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "Quantum-AI Native Dashboard Bridge Prototype"
        window.contentView = webView
        window.center()
        window.makeKeyAndOrderFront(nil)
        self.window = window
        NSApp.activate(ignoringOtherApps: true)

        webView.loadFileURL(webRoot.appendingPathComponent("index.html"), allowingReadAccessTo: webRoot)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard CommandLine.arguments.contains("--test") else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) {
            webView.evaluateJavaScript("({bridge: document.body.dataset.bridgeResult, subframe: document.body.dataset.subframeResult, unsupported: document.body.dataset.unsupportedOperationResult})") { value, error in
                guard error == nil,
                      let results = value as? [String: Any],
                      results["bridge"] as? String == "quantum-ai-xpc-peer-authorized",
                      results["subframe"] as? String == "denied",
                      results["unsupported"] as? String == "denied" else {
                    fputs("WKWebView/XPC bridge acceptance failed: \(String(describing: error)); results=\(String(describing: value))\n", stderr)
                    exit(1)
                }
                guard !self.finished else { return }
                self.finished = true
                print("PASS: bundled main-frame JavaScript reached the pinned XPC broker through WKWebView and received its reply")
                print("PASS: subframe bridge call rejected")
                print("PASS: unsupported native operation rejected")
                exit(0)
            }
        }
    }
}

@main
struct DashboardHostMain {
    @MainActor
    static func main() {
        guard CommandLine.arguments.count >= 4 else {
            fputs("usage: DashboardHost MACH_SERVICE_NAME TRUSTED_SERVER_REQUIREMENT WEB_ROOT [--test]\n", stderr)
            exit(64)
        }
        let app = NSApplication.shared
        let delegate = DashboardHostApp(
            serviceName: CommandLine.arguments[1],
            trustedServiceRequirement: CommandLine.arguments[2],
            webRoot: URL(fileURLWithPath: CommandLine.arguments[3], isDirectory: true)
        )
        app.setActivationPolicy(.regular)
        app.delegate = delegate
        withExtendedLifetime(delegate) {
            app.run()
        }
    }
}
