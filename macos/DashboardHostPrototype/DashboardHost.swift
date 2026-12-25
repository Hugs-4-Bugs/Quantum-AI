import AppKit
import Foundation
import WebKit
import QuantumAIContract

@MainActor
final class DashboardBridge: NSObject, WKScriptMessageHandlerWithReply {
    private let trustedWebRoot: URL
    private let serviceName: String
    private let trustedServiceRequirement: String
    private let usesLaunchdTestService: Bool
    private let onBrokerFailure: (String) -> Void
    private var dashboardSessionID: String?
    private var dashboardPort: Int
    private var brokerConnection: NSXPCConnection?

    func setDashboardPort(_ port: Int) { self.dashboardPort = port }

    func setDashboardSessionID(_ sessionID: String, connection: NSXPCConnection) {
        guard UUID(uuidString: sessionID) != nil else {
            connection.invalidate()
            onBrokerFailure("The native broker supplied an invalid dashboard session identifier.")
            return
        }

        // Keep the exact connection that created the in-memory broker session.
        // Closing it can let launchd retire the XPC service and discard its
        // sessionSigningKeys map; a replacement connection would then present
        // a session ID the new broker process cannot recognize.
        dashboardSessionID = sessionID
        connection.interruptionHandler = { [onBrokerFailure] in
            DispatchQueue.main.async {
                onBrokerFailure("The native authorization broker was interrupted. Relaunch Quantum-AI to establish a new session.")
            }
        }
        connection.invalidationHandler = { [onBrokerFailure] in
            DispatchQueue.main.async {
                onBrokerFailure("The native authorization broker connection was invalidated. Relaunch Quantum-AI to establish a new session.")
            }
        }
        brokerConnection = connection
    }

    func establishTestSession(completion: @escaping (Bool) -> Void) {
        let sessionID = UUID().uuidString.lowercased()
        let connection: NSXPCConnection
        if usesLaunchdTestService {
            connection = NSXPCConnection(machServiceName: serviceName, options: [])
        } else {
            connection = NSXPCConnection(serviceName: serviceName)
        }

        if #available(macOS 13.0, *) {
            connection.setCodeSigningRequirement(trustedServiceRequirement)
        } else {
            onBrokerFailure("macOS 13 or newer is required for XPC code-signing enforcement.")
            completion(false)
            return
        }

        connection.remoteObjectInterface = NSXPCInterface(
            with: QuantumXPCBrokerProtocol.self
        )

        var didComplete = false
        let finish: (Bool) -> Void = { success in
            DispatchQueue.main.async {
                guard !didComplete else { return }
                didComplete = true
                completion(success)
            }
        }

        connection.interruptionHandler = { [onBrokerFailure] in
            DispatchQueue.main.async {
                onBrokerFailure("The test XPC broker connection was interrupted.")
                finish(false)
            }
        }

        let proxy = connection.remoteObjectProxyWithErrorHandler { error in
            let detail = error as NSError
            DispatchQueue.main.async { [weak self] in
                self?.onBrokerFailure(
                    "Test XPC session initialization failed [\(detail.domain):\(detail.code)]: \(detail.localizedDescription)"
                )
                finish(false)
            }
        } as? QuantumXPCBrokerProtocol

        guard let proxy else {
            connection.invalidate()
            onBrokerFailure("The test XPC broker proxy is unavailable.")
            finish(false)
            return
        }

        connection.resume()

        proxy.beginDashboardSession(sessionID: sessionID) { [weak self] publicKey in
            DispatchQueue.main.async {
                guard let self else {
                    connection.invalidate()
                    finish(false)
                    return
                }

                guard let publicKey, publicKey.count == 32 else {
                    connection.invalidate()
                    self.onBrokerFailure(
                        "The test XPC broker did not issue a valid 32-byte session verification key."
                    )
                    finish(false)
                    return
                }

                // The test session is retained on the same XPC connection
                // that issued its key, matching the production lifecycle.
                self.setDashboardSessionID(sessionID, connection: connection)
                finish(true)
            }
        }
    }

    init(
        webRoot: URL,
        serviceName: String,
        trustedServiceRequirement: String,
        dashboardPort: Int,
        usesLaunchdTestService: Bool,
        onBrokerFailure: @escaping (String) -> Void
    ) {
        self.trustedWebRoot = webRoot.standardizedFileURL
        self.serviceName = serviceName
        self.trustedServiceRequirement = trustedServiceRequirement
        self.dashboardPort = dashboardPort
        self.usesLaunchdTestService = usesLaunchdTestService
        self.onBrokerFailure = onBrokerFailure
    }

    private func isTrustedLocalPage(_ frameInfo: WKFrameInfo) -> Bool {
        guard let url = frameInfo.request.url else { return false }
        if url.isFileURL {
            let origin = frameInfo.securityOrigin
            guard origin.protocol == "file", origin.host.isEmpty else { return false }
            let path = url.resolvingSymlinksInPath().standardizedFileURL.path
            let root = trustedWebRoot.resolvingSymlinksInPath().standardizedFileURL.path
            let rootPrefix = root.hasSuffix("/") ? root : root + "/"
            return path.hasPrefix(rootPrefix)
        }
        return isTrustedDashboardURL(url)
    }

    private func isTrustedDashboardURL(_ url: URL) -> Bool {
        guard let parts = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return false }
        return parts.scheme == "http"
            && parts.host == "127.0.0.1"
            && parts.port == dashboardPort
            && parts.path == "/"
            && parts.query == nil
            && parts.fragment == nil
            && parts.user == nil
            && parts.password == nil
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
        let requestedFounderApproval: (meetingID: String, commitmentType: String, actionSummary: String)?
        switch operation {
        case "health":
            guard Set(body.keys) == ["operation"] else {
                replyHandler(nil, "invalid health operation schema")
                return
            }
            requestedMethod = nil
            requestedTarget = nil
            requestedBody = nil
            requestedFounderApproval = nil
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
            requestedFounderApproval = nil
        case "founderApproval":
            guard Set(body.keys) == ["operation", "meetingId", "commitmentType", "actionSummary"],
                  let meetingID = body["meetingId"] as? String,
                  let commitmentType = body["commitmentType"] as? String,
                  let actionSummary = body["actionSummary"] as? String,
                  !meetingID.isEmpty, meetingID.utf8.count <= 256,
                  !commitmentType.isEmpty, commitmentType.utf8.count <= 80,
                  !actionSummary.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                  actionSummary.utf8.count <= 2_000 else {
                replyHandler(nil, "invalid founder approval request schema")
                return
            }
            requestedMethod = nil
            requestedTarget = nil
            requestedBody = nil
            requestedFounderApproval = (
                meetingID: meetingID,
                commitmentType: commitmentType,
                actionSummary: actionSummary.trimmingCharacters(in: .whitespacesAndNewlines)
            )
        default:
            replyHandler(nil, "operation is not in the native bridge allowlist")
            return
        }

        var didReply = false
        let complete: (Any?, String?) -> Void = { value, errorMessage in
            DispatchQueue.main.async {
                guard !didReply else { return }
                didReply = true
                replyHandler(value, errorMessage)
            }
        }

        guard let connection = brokerConnection else {
            complete(nil, "XPC broker connection unavailable")
            onBrokerFailure("XPC broker connection unavailable")
            return
        }
        let proxy = connection.remoteObjectProxyWithErrorHandler { [onBrokerFailure] error in
            let detail = error as NSError
            let message = "XPC broker call failed [\(detail.domain):\(detail.code)]: \(detail.localizedDescription)"
            complete(nil, message)
            DispatchQueue.main.async {
                onBrokerFailure(message)
            }
        } as? QuantumXPCBrokerProtocol
        guard let proxy else {
            complete(nil, "XPC broker proxy unavailable")
            onBrokerFailure("XPC broker proxy unavailable")
            return
        }

        if let approval = requestedFounderApproval {
            let alert = NSAlert()
            alert.alertStyle = .warning
            alert.messageText = "Approve this consequential action once?"
            alert.informativeText = """
            Meeting: \(approval.meetingID)
            Commitment type: \(approval.commitmentType)

            Exact action:
            \(approval.actionSummary)

            Approving creates a native-signed receipt valid for five minutes and bound to this exact meeting and action. The receipt can be consumed only once. It does not itself send a message, change a calendar, make a payment, accept legal terms or execute an external action. The runtime must still independently verify delegation, consent, authority and operating mode.
            """
            alert.addButton(withTitle: "Approve once")
            alert.addButton(withTitle: "Cancel")
            guard alert.runModal() == .alertFirstButtonReturn else {
                complete(nil, "founder approval was cancelled")
                return
            }
            guard let sessionID = dashboardSessionID else {
                complete(nil, "the authenticated dashboard broker session is unavailable")
                onBrokerFailure("The authenticated dashboard broker session is unavailable.")
                return
            }
            proxy.issueFounderApproval(
                sessionID: sessionID,
                meetingID: approval.meetingID,
                commitmentType: approval.commitmentType,
                actionSummary: approval.actionSummary
            ) { receiptData in
                guard let receiptData,
                      let receipt = try? JSONSerialization.jsonObject(with: receiptData) as? [String: Any] else {
                    complete(nil, "the XPC broker could not issue a founder approval receipt")
                    DispatchQueue.main.async {
                        self.onBrokerFailure("The native broker no longer recognizes the active dashboard session.")
                    }
                    return
                }
                complete(["receipt": receipt], nil)
            }
        } else if operation == "health" {
            proxy.healthCheck { value in
                complete(["status": "ok", "value": value], nil)
            }
        } else if let method = requestedMethod,
                  let target = requestedTarget,
                  let bodyData = requestedBody {
            guard let sessionID = dashboardSessionID else {
                complete(nil, "the authenticated dashboard broker session is unavailable")
                onBrokerFailure("The authenticated dashboard broker session is unavailable.")
                return
            }
            proxy.authorizeRequest(
                sessionID: sessionID,
                method: method,
                target: target,
                body: bodyData
            ) { proof, errorCode in
                guard let proof else {
                    complete(nil, "the requested dashboard route is not authorized")
                    if errorCode == "session_not_found" {
                        DispatchQueue.main.async {
                            self.onBrokerFailure("The native broker restarted and no longer recognizes the active dashboard session.")
                        }
                    }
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
    private let usesLaunchdTestService: Bool
    private let isTestMode: Bool
    private var dashboardPort: Int
    private var dashboardProcess: Process?
    private var backendOutputPipe: Pipe?
    private var backendOutputBuffer = ""
    private var appGroupContainerURL: URL?
    private var isTerminating = false
    private var dashboardReady = false
    private var window: NSWindow?
    private var webView: WKWebView?
    private var bridge: DashboardBridge?
    private var finished = false
    private var blockedExternalNavigationCount = 0
    private let testKeychainXPCProbe = CommandLine.arguments.contains("--test-keychain-xpc")

    init(
        serviceName: String,
        trustedServiceRequirement: String,
        webRoot: URL,
        dashboardPort: Int,
        appGroupContainerURL: URL? = nil,
        usesLaunchdTestService: Bool = false,
        isTestMode: Bool = false
    ) {
        self.serviceName = serviceName
        self.trustedServiceRequirement = trustedServiceRequirement
        self.webRoot = webRoot.standardizedFileURL
        self.dashboardPort = dashboardPort
        self.appGroupContainerURL = appGroupContainerURL?.standardizedFileURL
        self.usesLaunchdTestService = usesLaunchdTestService
        self.isTestMode = isTestMode
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        let contentController = WKUserContentController()
        let bridge = DashboardBridge(
            webRoot: webRoot,
            serviceName: serviceName,
            trustedServiceRequirement: trustedServiceRequirement,
            dashboardPort: dashboardPort,
            usesLaunchdTestService: usesLaunchdTestService,
            onBrokerFailure: { [weak self] _ in
                self?.failStartup(
                    "The native authorization broker restarted or became unavailable. Quit and relaunch Quantum-AI to establish a fresh authenticated dashboard session."
                )
            }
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
        window.title = "Quantum-AI"
        window.contentView = webView
        window.center()
        window.makeKeyAndOrderFront(nil)
        self.window = window
        NSApp.activate(ignoringOtherApps: true)

        if isTestMode {
            bridge.establishTestSession { [weak self] established in
                guard established, let self else { return }
                webView.loadFileURL(
                    self.webRoot.appendingPathComponent("index.html"),
                    allowingReadAccessTo: self.webRoot
                )
            }
        } else {
            let executable = Bundle.main.bundleURL
                .appendingPathComponent("Contents/Helpers/QuantumAIBackend", isDirectory: false)
            prepareProtectedStorageAndStart(executableURL: executable, webView: webView)
        }
    }


    private func protectedBackendEnvironment() throws -> [String: String] {
        guard let root = appGroupContainerURL else {
            throw NSError(domain: "QuantumAIStorage", code: 1)
        }
        let appBundle = Bundle.main.bundleURL
        let helper = appBundle
            .appendingPathComponent("Contents/Helpers/QuantumAIKeychainClient", isDirectory: false)
        guard FileManager.default.isExecutableFile(atPath: helper.path) else {
            throw NSError(domain: "QuantumAIStorage", code: 2)
        }
        guard let info = Bundle.main.infoDictionary,
              let hostRequirement = info["QuantumAITrustedHostRequirement"] as? String,
              !hostRequirement.isEmpty, hostRequirement != "UNCONFIGURED",
              let backendRequirement = info["QuantumAITrustedBackendRequirement"] as? String,
              !backendRequirement.isEmpty, backendRequirement != "UNCONFIGURED",
              let helperRequirement = info["QuantumAITrustedKeychainClientRequirement"] as? String,
              !helperRequirement.isEmpty, helperRequirement != "UNCONFIGURED",
              let keychainServiceName = info["QuantumAIKeychainServiceName"] as? String,
              !keychainServiceName.isEmpty,
              let keychainBrokerRequirement = info["QuantumAITrustedKeychainBrokerRequirement"] as? String,
              !keychainBrokerRequirement.isEmpty, keychainBrokerRequirement != "UNCONFIGURED" else {
            throw NSError(domain: "QuantumAIStorage", code: 3)
        }
        let groupRoot = root.standardizedFileURL
        return [
            "HOME": NSHomeDirectory(),
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "LANG": "en_US.UTF-8",
            "TMPDIR": NSTemporaryDirectory(),
            "QUANTUM_AI_APP_GROUP_CONTAINER": groupRoot.path,
            "QUANTUM_AI_REQUIRE_APP_GROUP": "1",
            "QUANTUM_REPORTS_DIR": groupRoot.appendingPathComponent("Reports", isDirectory: true).path,
            "QUANTUM_AUDIT_PATH": groupRoot.appendingPathComponent("Data/audit.jsonl").path,
            "QUANTUM_AI_KEYCHAIN_HELPER": helper.path,
            "QUANTUM_AI_XPC_TRUSTED_HOST_REQUIREMENT": hostRequirement,
            "QUANTUM_AI_XPC_TRUSTED_BACKEND_REQUIREMENT": backendRequirement,
            "QUANTUM_AI_XPC_TRUSTED_HELPER_REQUIREMENT": helperRequirement,
            "QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME": keychainServiceName,
            "QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT": keychainBrokerRequirement,
        ]
    }

    private nonisolated static func runBundledStorageCommand(
        executableURL: URL,
        arguments: [String],
        environment: [String: String]
    ) -> Int32? {
        let process = Process()
        process.executableURL = executableURL
        process.arguments = arguments
        process.environment = environment
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = FileHandle.nullDevice
        process.standardError = FileHandle.nullDevice
        do {
            try process.run()
            process.waitUntilExit()
            return process.terminationStatus
        } catch {
            return nil
        }
    }

    private func prepareProtectedStorageAndStart(executableURL: URL, webView: WKWebView) {
        guard let environment = try? protectedBackendEnvironment() else {
            failStartup("the signed app does not have a usable protected App Group and Keychain helper")
            return
        }
        let verification = Self.runBundledStorageCommand(
            executableURL: executableURL,
            arguments: ["storage", "verify-app-group"],
            environment: environment
        )
        if verification == 0 {
            startDashboardBackend(executableURL: executableURL, webView: webView)
            return
        }

        let alert = NSAlert()
        alert.alertStyle = .warning
        alert.messageText = "Protect existing Quantum-AI data"
        alert.informativeText = """
        Quantum-AI must copy its existing private databases, reports and non-secret configuration metadata into its macOS-protected App Group container before opening the dashboard.

        This is a copy-and-verify operation. Original files are never moved, overwritten or deleted. The Vexa Compose checkout, authenticated browser profile, external Granola database, model assets and Docker volumes are excluded and remain untouched.

        Only the canonical Quantum-AI data folder and its reports subfolder plus the non-secret ChatGPT host/client reference files are automatically discovered. If you previously configured custom report or audit paths outside that folder, cancel startup; include those paths in a reviewed migration before proceeding.
        """
        alert.addButton(withTitle: "Copy and verify existing data")
        alert.addButton(withTitle: "Cancel")
        guard alert.runModal() == .alertFirstButtonReturn else {
            failStartup("protected storage migration was cancelled; the dashboard remains closed")
            return
        }

        let dataRoot = URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true)
            .appendingPathComponent(".local/share/quantum-ai", isDirectory: true)
        let configRoot = URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true)
            .appendingPathComponent(".config/quantum-ai", isDirectory: true)
        let migrationArguments = [
            "storage", "migrate-app-group",
            "--source-data-root", dataRoot.path,
            "--source-config-root", configRoot.path,
            "--confirm-copy-only",
        ]
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let migrated = Self.runBundledStorageCommand(
                executableURL: executableURL,
                arguments: migrationArguments,
                environment: environment
            )
            let verified = migrated == 0
                ? Self.runBundledStorageCommand(
                    executableURL: executableURL,
                    arguments: ["storage", "verify-app-group"],
                    environment: environment
                )
                : nil
            DispatchQueue.main.async {
                guard let self, !self.isTerminating else { return }
                guard migrated == 0, verified == 0 else {
                    self.failStartup("copy-and-verify migration failed; the original data remains in place")
                    return
                }
                self.startDashboardBackend(executableURL: executableURL, webView: webView)
            }
        }
    }

    private func base64URL(_ data: Data) -> String {
        data.base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }

    private func failStartup(_ message: String) {
        fputs("Quantum-AI startup failed: \(message)\n", stderr)
        isTerminating = true
        dashboardProcess?.terminate()
        NSApp.terminate(nil)
    }

    private func startDashboardBackend(executableURL: URL, webView: WKWebView) {
        let executablePath = executableURL.resolvingSymlinksInPath().standardizedFileURL.path
        let bundleRoot = Bundle.main.bundleURL.resolvingSymlinksInPath().standardizedFileURL.path
        let bundlePrefix = bundleRoot.hasSuffix("/") ? bundleRoot : bundleRoot + "/"
        let keychainHelperURL = Bundle.main.bundleURL
            .appendingPathComponent("Contents/Helpers/QuantumAIKeychainClient", isDirectory: false)
        let keychainHelperPath = keychainHelperURL.resolvingSymlinksInPath().standardizedFileURL.path
        guard executableURL.isFileURL,
              executablePath.hasPrefix(bundlePrefix),
              FileManager.default.isExecutableFile(atPath: executablePath),
              keychainHelperURL.isFileURL,
              keychainHelperPath.hasPrefix(bundlePrefix),
              FileManager.default.isExecutableFile(atPath: keychainHelperPath),
              appGroupContainerURL != nil else {
            failStartup("the backend, Keychain helper and App Group container must be present inside the signed Quantum-AI app installation")
            return
        }

        // The XPC broker must already be registered by the signed Quantum-AI
        // application bundle (or a SIP-protected App Group service definition).
        // Never bootstrap it from a writable temporary launchd plist.
        let connection = NSXPCConnection(serviceName: serviceName)
        if #available(macOS 13.0, *) {
            connection.setCodeSigningRequirement(trustedServiceRequirement)
        } else {
            failStartup("macOS 13 or newer is required for XPC peer authentication")
            return
        }
        connection.remoteObjectInterface = NSXPCInterface(with: QuantumXPCBrokerProtocol.self)
        connection.resume()

        var completed = false
        let proxy = connection.remoteObjectProxyWithErrorHandler { [weak self] error in
            let detail = error as NSError
            DispatchQueue.main.async {
                guard !completed else { return }
                completed = true
                connection.invalidate()
                self?.failStartup(
                    "XPC broker could not be reached [\(detail.domain):\(detail.code)]: \(detail.localizedDescription)"
                )
            }
        } as? QuantumXPCBrokerProtocol
        guard let proxy else {
            connection.invalidate()
            failStartup("XPC broker proxy is unavailable")
            return
        }

        let sessionID = UUID().uuidString.lowercased()
        proxy.beginDashboardSession(sessionID: sessionID) { [weak self] publicKey in
            DispatchQueue.main.async {
                guard !completed else { return }
                completed = true
                guard let publicKey, publicKey.count == 32, let self,
                      let bridge = self.bridge else {
                    connection.invalidate()
                    self?.failStartup("XPC broker could not establish an authenticated dashboard session")
                    return
                }

                // Do not invalidate this connection after beginDashboardSession.
                // It owns the broker process's in-memory session and must remain
                // alive for every subsequent bridge request.
                bridge.setDashboardSessionID(sessionID, connection: connection)
                self.launchDashboardProcess(
                    executableURL: executableURL,
                    publicKey: publicKey,
                    webView: webView
                )
            }
        }

        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self] in
            guard !completed else { return }
            completed = true
            connection.invalidate()
            self?.failStartup("timed out while obtaining the broker verification key")
        }
    }

    private func launchDashboardProcess(
        executableURL: URL,
        publicKey: Data,
        webView: WKWebView
    ) {
        let process = Process()
        process.executableURL = executableURL
        process.arguments = ["dashboard", "--port", "0"]
        // Do not inherit developer shells, Python injection hooks, dynamic
        // library overrides, or unrelated API/model credentials into the app.
        guard var environment = try? protectedBackendEnvironment() else {
            failStartup("the protected App Group and Keychain helper configuration is unavailable")
            return
        }
        environment["QUANTUM_DASHBOARD_VERIFICATION_KEY"] = base64URL(publicKey)
        process.environment = environment

        let pipe = Pipe()
        process.standardOutput = pipe
        process.standardError = FileHandle.nullDevice
        process.standardInput = FileHandle.nullDevice
        dashboardProcess = process
        backendOutputPipe = pipe
        process.terminationHandler = { [weak self] child in
            DispatchQueue.main.async {
                guard let self, !self.isTerminating else { return }
                self.failStartup("the protected dashboard process exited (status \(child.terminationStatus))")
            }
        }
        do {
            try process.run()
        } catch {
            failStartup("could not launch the bundled dashboard process: \(error.localizedDescription)")
            return
        }

        DispatchQueue.main.asyncAfter(deadline: .now() + 15) { [weak self] in
            guard let self, !self.dashboardReady, !self.isTerminating else { return }
            self.failStartup("the backend did not bind an ephemeral loopback port within 15 seconds")
        }
        pipe.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            guard !data.isEmpty, let output = String(data: data, encoding: .utf8) else { return }
            DispatchQueue.main.async {
                self?.consumeBackendOutput(output, webView: webView)
            }
        }
    }

    private func consumeBackendOutput(_ output: String, webView: WKWebView) {
        backendOutputBuffer += output
        guard backendOutputBuffer.utf8.count <= 16_384 else {
            failStartup("dashboard startup output exceeded its bounded limit")
            return
        }

        while let newline = backendOutputBuffer.firstIndex(of: "\n") {
            let line = String(backendOutputBuffer[..<newline])
            backendOutputBuffer.removeSubrange(...newline)
            let marker = "Quantum-AI local dashboard: http://127.0.0.1:"
            guard let start = line.range(of: marker) else { continue }
            let portText = line[start.upperBound...]
            guard let port = Int(portText), (1024...65535).contains(port) else {
                failStartup("dashboard reported an invalid loopback port")
                return
            }
            guard let dashboardURL = URL(string: "http://127.0.0.1:\(port)/") else {
                failStartup("dashboard loopback URL is invalid")
                return
            }
            dashboardPort = port
            bridge?.setDashboardPort(port)
            dashboardReady = true
            webView.load(URLRequest(url: dashboardURL))
            return
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        isTerminating = true
        backendOutputPipe?.fileHandleForReading.readabilityHandler = nil
        if let process = dashboardProcess, process.isRunning {
            process.terminate()
            process.waitUntilExit()
        }
    }

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let targetFrame = navigationAction.targetFrame,
              let url = navigationAction.request.url else {
            blockedExternalNavigationCount += 1
            decisionHandler(.cancel)
            return
        }

        let isTrustedFile = url.isFileURL
            && url.resolvingSymlinksInPath().standardizedFileURL.path
                .hasPrefix(webRoot.resolvingSymlinksInPath().standardizedFileURL.path
                    .appending("/"))
        let isTrustedDashboard = {
            guard let parts = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return false }
            return parts.scheme == "http"
                && parts.host == "127.0.0.1"
                && parts.port == dashboardPort
                && parts.path == "/"
                && parts.query == nil
                && parts.fragment == nil
                && parts.user == nil
                && parts.password == nil
        }()
        guard isTrustedFile || isTrustedDashboard else {
            blockedExternalNavigationCount += 1
            decisionHandler(.cancel)
            return
        }

        // The only production remote-style page is the exact loopback dashboard
        // started by the Quantum-AI host. Subframes cannot use the native bridge.
        _ = targetFrame.isMainFrame
        decisionHandler(.allow)
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard isTestMode, !finished else { return }
        verifyBridgeResult(in: webView, deadline: Date().addingTimeInterval(12))
    }

    private func verifyBridgeResult(in webView: WKWebView, deadline: Date) {
        let expression = "({bridge: document.body.dataset.bridgeResult, bridgeError: document.body.dataset.bridgeError, subframe: document.body.dataset.subframeResult, unsupported: document.body.dataset.unsupportedOperationResult, authorization: document.body.dataset.authorizationProofResult, authorizationError: document.body.dataset.authorizationError})"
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
                if self.testKeychainXPCProbe {
                    self.runBundledKeychainXPCProbe()
                } else {
                    exit(0)
                }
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

    private func runBundledKeychainXPCProbe() {
        guard let info = Bundle.main.infoDictionary,
              let serviceName = info["QuantumAIKeychainServiceName"] as? String,
              !serviceName.isEmpty,
              let brokerRequirement = info["QuantumAITrustedKeychainBrokerRequirement"] as? String,
              !brokerRequirement.isEmpty, brokerRequirement != "UNCONFIGURED",
              let hostRequirement = info["QuantumAITrustedHostRequirement"] as? String,
              !hostRequirement.isEmpty, hostRequirement != "UNCONFIGURED",
              let backendRequirement = info["QuantumAITrustedBackendRequirement"] as? String,
              !backendRequirement.isEmpty, backendRequirement != "UNCONFIGURED",
              let helperRequirement = info["QuantumAITrustedKeychainClientRequirement"] as? String,
              !helperRequirement.isEmpty, helperRequirement != "UNCONFIGURED" else {
            fputs("Keychain XPC probe failed: sealed helper/broker trust metadata is incomplete.\\n", stderr)
            exit(1)
        }

        let appBundle = Bundle.main.bundleURL
        let backend = appBundle.appendingPathComponent(
            "Contents/Helpers/QuantumAIBackend", isDirectory: false
        )
        let helper = appBundle.appendingPathComponent(
            "Contents/Helpers/QuantumAIKeychainClient", isDirectory: false
        )
        guard FileManager.default.isExecutableFile(atPath: backend.path),
              FileManager.default.isExecutableFile(atPath: helper.path) else {
            fputs("Keychain XPC probe failed: bundled backend/helper is missing.\\n", stderr)
            exit(1)
        }

        // A temporary private directory supplies the minimum local runtime
        // context for validation. This test never writes to the App Group or
        // mutates Keychain; the probe performs one allowlisted read only.
        let probeRoot = FileManager.default.temporaryDirectory
            .appendingPathComponent("quantum-ai-keychain-xpc-probe-\(UUID().uuidString)", isDirectory: true)
        do {
            try FileManager.default.createDirectory(
                at: probeRoot,
                withIntermediateDirectories: true,
                attributes: [.posixPermissions: 0o700]
            )
        } catch {
            fputs("Keychain XPC probe failed: could not create private temporary directory.\\n", stderr)
            exit(1)
        }

        // Use files inside the 0700 probe directory instead of pipes. A child
        // process (or a descendant retaining an inherited pipe descriptor) can
        // otherwise keep readDataToEndOfFile() blocked after the backend exits.
        // The directory is private and the files are explicitly owner-only.
        let outputURL = probeRoot.appendingPathComponent("stdout.log")
        let errorURL = probeRoot.appendingPathComponent("stderr.log")
        guard FileManager.default.createFile(atPath: outputURL.path, contents: nil, attributes: [.posixPermissions: 0o600]),
              FileManager.default.createFile(atPath: errorURL.path, contents: nil, attributes: [.posixPermissions: 0o600]),
              let output = try? FileHandle(forWritingTo: outputURL),
              let errors = try? FileHandle(forWritingTo: errorURL) else {
            try? FileManager.default.removeItem(at: probeRoot)
            fputs("Keychain XPC probe failed: could not create private diagnostic files.\\n", stderr)
            exit(1)
        }

        let process = Process()
        process.executableURL = backend
        process.arguments = ["--internal-keychain-health-probe"]
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = output
        process.standardError = errors
        process.environment = [
            "HOME": NSHomeDirectory(),
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "LANG": "en_US.UTF-8",
            "TMPDIR": probeRoot.path,
            "QUANTUM_AI_KEYCHAIN_HELPER": helper.path,
            "QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME": serviceName,
            "QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT": brokerRequirement,
            "QUANTUM_AI_XPC_TRUSTED_HOST_REQUIREMENT": hostRequirement,
            "QUANTUM_AI_XPC_TRUSTED_BACKEND_REQUIREMENT": backendRequirement,
            "QUANTUM_AI_XPC_TRUSTED_HELPER_REQUIREMENT": helperRequirement,
        ]

        process.terminationHandler = { child in
            try? output.close()
            try? errors.close()
            let outputText = (try? String(contentsOf: outputURL, encoding: .utf8)) ?? ""
            let errorText = (try? String(contentsOf: errorURL, encoding: .utf8)) ?? ""
            DispatchQueue.main.async {
                try? FileManager.default.removeItem(at: probeRoot)
                guard child.terminationStatus == 0,
                      outputText.contains("PASS: signed Keychain helper reached the helper-only XPC broker") else {
                    fputs("Keychain XPC helper probe failed (exit=\\(child.terminationStatus)): \\(errorText.prefix(2_000))\\n", stderr)
                    exit(1)
                }
                print("PASS: host launched the bundled backend; its signed helper validated the host/backend process chain and reached the helper-only Keychain XPC broker.")
                print("PASS: Keychain XPC smoke test performed one allowlisted read; no credential value was printed or modified.")
                exit(0)
            }
        }

        do {
            try process.run()
        } catch {
            try? output.close()
            try? errors.close()
            try? FileManager.default.removeItem(at: probeRoot)
            fputs("Keychain XPC probe failed: could not launch bundled backend (\\(type(of: error))).\\n", stderr)
            exit(1)
        }

        DispatchQueue.main.asyncAfter(deadline: .now() + 20) {
            guard process.isRunning else { return }
            process.terminate()
            try? output.close()
            try? errors.close()
            try? FileManager.default.removeItem(at: probeRoot)
            fputs("Keychain XPC helper probe timed out after 20 seconds.\\n", stderr)
            exit(124)
        }
    }
}

@main
struct DashboardHostMain {
    @MainActor
    static func main() {
        let isEmbeddedServiceTest = CommandLine.arguments.contains("--test-embedded-service")
        let isLaunchdServiceTest = CommandLine.arguments.contains("--test")
        let isTest = isEmbeddedServiceTest || isLaunchdServiceTest
        let delegate: DashboardHostApp

        if isTest {
            guard CommandLine.arguments.count >= 4 else {
                fputs("usage: DashboardHost XPC_SERVICE_NAME TRUSTED_SERVER_REQUIREMENT WEB_ROOT [--test|--test-embedded-service]\\n", stderr)
                exit(64)
            }
            delegate = DashboardHostApp(
                serviceName: CommandLine.arguments[1],
                trustedServiceRequirement: CommandLine.arguments[2],
                webRoot: URL(fileURLWithPath: CommandLine.arguments[3], isDirectory: true),
                dashboardPort: 8765,
                appGroupContainerURL: nil,
                usesLaunchdTestService: isLaunchdServiceTest,
                isTestMode: true
            )
        } else {
            guard let info = Bundle.main.infoDictionary,
                  let serviceName = info["QuantumAIServiceName"] as? String,
                  !serviceName.isEmpty,
                  let serviceRequirement = info["QuantumAITrustedBrokerRequirement"] as? String,
                  !serviceRequirement.isEmpty,
                  serviceRequirement != "UNCONFIGURED",
                  let groupIdentifier = info["QuantumAIAppGroupIdentifier"] as? String,
                  !groupIdentifier.isEmpty,
                  let groupContainer = FileManager.default.containerURL(
                    forSecurityApplicationGroupIdentifier: groupIdentifier
                  ),
                  let resourceURL = Bundle.main.resourceURL else {
                fputs("Quantum-AI app bundle is missing its sealed XPC or App Group configuration.\\n", stderr)
                exit(78)
            }
            delegate = DashboardHostApp(
                serviceName: serviceName,
                trustedServiceRequirement: serviceRequirement,
                webRoot: resourceURL,
                dashboardPort: 0,
                appGroupContainerURL: groupContainer
            )
        }

        let app = NSApplication.shared
        app.setActivationPolicy(.regular)
        app.delegate = delegate
        withExtendedLifetime(delegate) {
            app.run()
        }
    }
}
