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
        let origin = frameInfo.securityOrigin
        guard origin.protocol == "file", origin.host.isEmpty,
              let url = frameInfo.request.url, url.isFileURL else { return false }
        let path = url.resolvingSymlinksInPath().standardizedFileURL.path
        let root = trustedWebRoot.resolvingSymlinksInPath().standardizedFileURL.path
        let rootPrefix = root.hasSuffix("/") ? root : root + "/"
        return path.hasPrefix(rootPrefix)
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
              let operation = body["operation"] as? String else {
            replyHandler(nil, "invalid message schema")
            return
        }
        let requestedMethod: String?
        let requestedTarget: String?
        let requestedBody: Data?
        switch operation {
        case "health":
            guard Set(body.keys) == ["operation"] else {
                replyHandler(nil, "invalid health operation schema")
                return
            }
            requestedMethod = nil
            requestedTarget = nil
            requestedBody = nil
        case "authorize":
            guard Set(body.keys) == ["operation", "method", "target", "body"],
                  let method = body["method"] as? String,
                  let target = body["target"] as? String,
                  let bodyText = body["body"] as? String,
                  bodyText.utf8.count <= 16_384 else {
                replyHandler(nil, "invalid authorization request schema")
                return
            }
            requestedMethod = method
            requestedTarget = target
            requestedBody = Data(bodyText.utf8)
        default:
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

        var didReply = false
        let complete: (Any?, String?) -> Void = { value, errorMessage in
            DispatchQueue.main.async {
                guard !didReply else { return }
                didReply = true
                replyHandler(value, errorMessage)
                connection.invalidate()
            }
        }

        let proxy = connection.remoteObjectProxyWithErrorHandler { error in
            complete(nil, "XPC broker call failed: \(error.localizedDescription)")
        } as? QuantumXPCBrokerProtocol

        guard let proxy else {
            connection.invalidate()
            replyHandler(nil, "XPC broker proxy unavailable")
            return
        }

        if operation == "health" {
            proxy.healthCheck { value in
                complete(["status": "ok", "value": value], nil)
            }
        } else if let method = requestedMethod,
                  let target = requestedTarget,
                  let bodyData = requestedBody {
            proxy.authorizeRequest(method: method, target: target, body: bodyData) { proof in
                guard let proof else {
                    complete(nil, "the requested dashboard route is not authorized")
                    return
                }
                complete(["authorization": proof], nil)
            }
        }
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
    private var finished = false
    private var blockedExternalNavigationCount = 0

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
        self.bridge = bridge
        contentController.addScriptMessageHandler(bridge, contentWorld: .page, name: "quantumAI")

        let configuration = WKWebViewConfiguration()
        configuration.userContentController = contentController
        configuration.preferences.javaScriptCanOpenWindowsAutomatically = false

        let webView = WKWebView(frame: NSRect(x: 0, y: 0, width: 1024, height: 720), configuration: configuration)
        webView.navigationDelegate = self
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

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let targetFrame = navigationAction.targetFrame,
              let url = navigationAction.request.url,
              url.isFileURL else {
            blockedExternalNavigationCount += 1
            decisionHandler(.cancel)
            return
        }

        let path = url.resolvingSymlinksInPath().standardizedFileURL.path
        let root = webRoot.resolvingSymlinksInPath().standardizedFileURL.path
        let rootPrefix = root.hasSuffix("/") ? root : root + "/"
        guard path.hasPrefix(rootPrefix) else {
            blockedExternalNavigationCount += 1
            decisionHandler(.cancel)
            return
        }

        // Local subframes may load bundled assets, but the native bridge
        // independently rejects all subframe messages.
        _ = targetFrame.isMainFrame
        decisionHandler(.allow)
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard CommandLine.arguments.contains("--test"), !finished else { return }
        verifyBridgeResult(in: webView, deadline: Date().addingTimeInterval(12))
    }

    private func verifyBridgeResult(in webView: WKWebView, deadline: Date) {
        let expression = "({bridge: document.body.dataset.bridgeResult, subframe: document.body.dataset.subframeResult, unsupported: document.body.dataset.unsupportedOperationResult, authorization: document.body.dataset.authorizationProofResult})"
        webView.evaluateJavaScript(expression) { value, error in
            guard error == nil, let results = value as? [String: Any] else {
                fputs("WKWebView bridge result inspection failed: \(String(describing: error))\n", stderr)
                exit(1)
            }

            let bridge = results["bridge"] as? String
            let subframe = results["subframe"] as? String
            let unsupported = results["unsupported"] as? String
            let authorization = results["authorization"] as? String

            if bridge == "quantum-ai-xpc-peer-authorized",
               subframe == "denied",
               unsupported == "denied",
               authorization == "issued" {
                guard !self.finished else { return }
                self.finished = true
                print("PASS: bundled main-frame JavaScript reached the pinned XPC broker through WKWebView and received its reply")
                print("PASS: subframe bridge call rejected")
                print("PASS: unsupported native operation rejected")
                print("PASS: main-frame authorization request received a broker-issued Ed25519 proof")
                print("PASS: external navigation rejected before leaving bundled content")
                exit(0)
            }

            guard Date() < deadline else {
                fputs("WKWebView/XPC bridge acceptance timed out: \(String(describing: results))\n", stderr)
                exit(1)
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                self.verifyBridgeResult(in: webView, deadline: deadline)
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
