import CryptoKit
import Darwin
import Foundation
import QuantumAIContract
import Security

private let protectedRoutes: [String: Set<String>] = [
    "GET": [
        "/api/sync-status",
        "/api/integrations/status",
        "/api/participant-roster",
        "/api/message",
        "/api/messages",
        "/api/reports",
        "/api/reports/detail",
        "/api/reports/download",
        "/api/snapshot",
    ],
    "POST": [
        "/api/integrations/hostinger/connect",
        "/api/integrations/hostinger/disconnect",
        "/api/integrations/google/connect",
        "/api/integrations/google/disconnect",
        "/api/refresh",
        "/api/attendance/delegate",
        "/api/attendance/delegate-email",
        "/api/attendance/revoke",
        "/api/reports/correct",
        "/api/reports/export",
    ],
]

private func base64URL(_ data: Data) -> String {
    data.base64EncodedString()
        .replacingOccurrences(of: "+", with: "-")
        .replacingOccurrences(of: "/", with: "_")
        .replacingOccurrences(of: "=", with: "")
}

private func hexString(_ data: Data) -> String {
    data.map { String(format: "%02x", $0) }.joined()
}

private func validRequestTarget(_ target: String, method: String) -> Bool {
    guard let routes = protectedRoutes[method],
          !target.isEmpty,
          target.utf8.count <= 4096,
          target.first == "/",
          !target.hasPrefix("//"),
          !target.contains("#"),
          !target.contains("\\"),
          
          !target.unicodeScalars.contains(where: { CharacterSet.controlCharacters.contains($0) })
    else { return false }

    let path = target.split(separator: "?", maxSplits: 1, omittingEmptySubsequences: false).first.map(String.init) ?? ""
    guard !path.contains("%") else { return false }
    return routes.contains(path)
}

final class Broker: NSObject, QuantumXPCBrokerProtocol {
    private let signingKeyLock = NSLock()
    private var sessionSigningKeys: [String: Curve25519.Signing.PrivateKey] = [:]

    func healthCheck(reply: @escaping (String) -> Void) {
#if BROKER_UPGRADE_TEST
        reply("quantum-ai-xpc-peer-authorized-v2")
#else
        reply("quantum-ai-xpc-peer-authorized")
#endif
    }

    func issueFounderApproval(
        sessionID: String,
        meetingID: String,
        commitmentType: String,
        actionSummary: String,
        reply: @escaping (Data?) -> Void
    ) {
        let allowedCommitments: Set<String> = [
            "pricing", "discount", "scope", "delivery_date", "sla",
            "legal_terms", "refund", "hiring_decision", "offer",
            "spend", "resource_allocation",
        ]
        let summary = actionSummary.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !meetingID.isEmpty, meetingID.utf8.count <= 256,
              !meetingID.contains("\n"), !meetingID.contains("\r"),
              allowedCommitments.contains(commitmentType),
              !summary.isEmpty, summary.utf8.count <= 2_000 else {
            reply(nil)
            return
        }

        let approvalID = UUID().uuidString.lowercased()
        let approvedAt = Int(Date().timeIntervalSince1970)
        var generator = SystemRandomNumberGenerator()
        let nonce = Data((0..<16).map { _ in UInt8.random(in: 0...255, using: &generator) })
        let founderPrincipal = "uid:\(getuid())"
        let actionDigest = hexString(Data(SHA256.hash(data: Data(summary.utf8))))
        let canonical = [
            "quantum-ai-founder-approval-v1",
            approvalID,
            meetingID,
            commitmentType,
            actionDigest,
            founderPrincipal,
            String(approvedAt),
            base64URL(nonce),
        ].joined(separator: "\n")

        signingKeyLock.lock()
        let activeKey = sessionSigningKeys[sessionID]
        signingKeyLock.unlock()
        guard UUID(uuidString: sessionID) != nil,
              let activeKey,
              let signature = try? activeKey.signature(for: Data(canonical.utf8)) else {
            reply(nil)
            return
        }
        let receipt: [String: Any] = [
            "approval_id": approvalID,
            "meeting_id": meetingID,
            "commitment_type": commitmentType,
            "action_digest": actionDigest,
            "founder_principal": founderPrincipal,
            "approved_at": approvedAt,
            "nonce": base64URL(nonce),
            "signature": base64URL(signature),
        ]
        guard let encoded = try? JSONSerialization.data(withJSONObject: receipt, options: [.sortedKeys]) else {
            reply(nil)
            return
        }
        reply(encoded)
    }

    func beginDashboardSession(sessionID: String, reply: @escaping (Data?) -> Void) {
        guard UUID(uuidString: sessionID) != nil else {
            reply(nil)
            return
        }
        // Session keys are memory-only and bound to an unguessable host-issued
        // UUID. A broker crash clears the map; old session IDs then fail closed
        // instead of silently signing with a new process key.
        let key = Curve25519.Signing.PrivateKey()
        signingKeyLock.lock()
        sessionSigningKeys.removeAll()
        sessionSigningKeys[sessionID] = key
        signingKeyLock.unlock()
        reply(key.publicKey.rawRepresentation)
    }

    func authorizeRequest(
        sessionID: String,
        method: String,
        target: String,
        body: Data,
        reply: @escaping (String?, String?) -> Void
    ) {
        signingKeyLock.lock()
        let activeKey = sessionSigningKeys[sessionID]
        signingKeyLock.unlock()
        guard UUID(uuidString: sessionID) != nil, let activeKey else {
            reply(nil, "session_not_found")
            return
        }
        guard validRequestTarget(target, method: method),
              body.count <= 16_384,
              (method != "GET" || body.isEmpty)
        else {
            reply(nil, "request_not_authorized")
            return
        }

        let issuedAt = Int(Date().timeIntervalSince1970)
        var generator = SystemRandomNumberGenerator()
        let nonce = Data((0..<16).map { _ in UInt8.random(in: 0...255, using: &generator) })
        let digest = hexString(Data(SHA256.hash(data: body)))
        let canonical = [
            "quantum-ai-dashboard-request-v1",
            method,
            target,
            digest,
            String(issuedAt),
            base64URL(nonce),
        ].joined(separator: "\n")
        guard let message = canonical.data(using: .utf8) else {
            reply(nil, "signing_failed")
            return
        }
        guard let signature = try? activeKey.signature(for: message) else {
            reply(nil, "signing_failed")
            return
        }

        let envelope: [String: Any] = [
            "v": 1,
            "ts": issuedAt,
            "nonce": base64URL(nonce),
            "sig": base64URL(signature),
        ]
        guard let json = try? JSONSerialization.data(withJSONObject: envelope, options: [.sortedKeys]) else {
            reply(nil, "signing_failed")
            return
        }
        reply(base64URL(json), nil)
    }
}

final class ListenerDelegate: NSObject, NSXPCListenerDelegate {
    private let broker = Broker()
    private let trustedClientRequirement: String

    init(trustedClientRequirement: String) {
        self.trustedClientRequirement = trustedClientRequirement
        super.init()
    }

    func listener(
        _ listener: NSXPCListener,
        shouldAcceptNewConnection newConnection: NSXPCConnection
    ) -> Bool {
        // Apply the peer requirement to each accepted connection before it is
        // resumed. This is Apple's documented server-side NSXPC pattern.
        newConnection.setCodeSigningRequirement(trustedClientRequirement)
        newConnection.exportedInterface = NSXPCInterface(with: QuantumXPCBrokerProtocol.self)
        newConnection.exportedObject = broker
        newConnection.invalidationHandler = {}
        newConnection.resume()
        return true
    }
}

func fail(_ message: String, code: Int32 = 1) -> Never {
    fputs("Quantum-AI XPC broker: \(message)\n", stderr)
    exit(code)
}

@main
struct BrokerServiceMain {
    static func main() {
        if #available(macOS 13.0, *) {
            let listener: NSXPCListener
            let trustedClientRequirement: String
            if CommandLine.arguments.count == 4, CommandLine.arguments[3] == "--test-launchd" {
                // Isolated CI proof only: an explicit test flag selects the
                // temporary launchd service. Production always uses the
                // embedded XPC service and its sealed bundle metadata.
                listener = NSXPCListener(machServiceName: CommandLine.arguments[1])
                trustedClientRequirement = CommandLine.arguments[2]
            } else {
                // Production: launchd starts this embedded XPC service from the
                // signed Quantum-AI app bundle. Its sealed Info.plist pins the
                // one allowed native host requirement.
                guard let requirement = Bundle.main.infoDictionary?["QuantumAITrustedClientRequirement"] as? String,
                      !requirement.isEmpty,
                      requirement != "UNCONFIGURED" else {
                    fail("signed app bundle has no trusted-host code-signing requirement", code: 78)
                }
                listener = NSXPCListener.service()
                trustedClientRequirement = requirement
            }
            let delegate = ListenerDelegate(trustedClientRequirement: trustedClientRequirement)
            listener.delegate = delegate
            listener.resume()
            withExtendedLifetime(delegate) {
                RunLoop.current.run()
            }
        } else {
            fail("macOS 13 or newer is required for peer code-signing enforcement", code: 78)
        }
    }
}
