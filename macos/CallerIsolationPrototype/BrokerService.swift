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

private func isValidMailboxAccount(_ account: String) -> Bool {
    guard account.utf8.count >= 3, account.utf8.count <= 254,
          !account.unicodeScalars.contains(where: {
              CharacterSet.whitespacesAndNewlines.contains($0)
                  || CharacterSet.controlCharacters.contains($0)
          }) else { return false }
    let parts = account.split(separator: "@", omittingEmptySubsequences: false)
    guard parts.count == 2,
          !parts[0].isEmpty, parts[0].utf8.count <= 64,
          !parts[1].isEmpty, parts[1].utf8.count <= 253,
          parts[1].contains("."), !parts[1].hasPrefix("."),
          !parts[1].hasSuffix("."), !parts[1].contains("..") else { return false }
    let localAllowed = CharacterSet(charactersIn: "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.!#$%&'*+/=?^_`{|}~-")
    let domainLabels = parts[1].split(separator: ".", omittingEmptySubsequences: false)
    guard parts[0].unicodeScalars.allSatisfy({ localAllowed.contains($0) }) else { return false }
    return domainLabels.allSatisfy { label in
        !label.isEmpty && !label.hasPrefix("-") && !label.hasSuffix("-")
            && label.unicodeScalars.allSatisfy {
                CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "-")).contains($0)
            }
    }
}

private func isApprovedKeychainRecord(service: String, account: String) -> Bool {
    guard !service.isEmpty, service.utf8.count <= 128,
          !account.isEmpty, account.utf8.count <= 512,
          !service.contains("\0"), !account.contains("\0")
    else { return false }

    switch service {
    case "quantum-ai-siwc":
        return account.hasPrefix("oaiapp_")
            && account.count >= 12
            && account.unicodeScalars.allSatisfy { CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "_-")).contains($0) }
    case "quantum-ai-google-meet":
        return account == "founder"
    case "quantum-ai-vexa":
        return account == "local-self-host"
    case "quantum-ai-vexa-profile":
        return account == "founder-receipt-hmac-key"
    case "quantum-ai-hostinger-mail-settings":
        return account == "selected-mailbox"
    case "quantum-ai-hostinger-mail":
        return isValidMailboxAccount(account)
    default:
        return false
    }
}

private func keychainQuery(service: String, account: String) -> [String: Any] {
    [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: service,
        kSecAttrAccount as String: account,
    ]
}

final class Broker: NSObject, QuantumXPCBrokerProtocol {
    private let signingKeyLock = NSLock()
    private var signingKey = Curve25519.Signing.PrivateKey()

    func healthCheck(reply: @escaping (String) -> Void) {
        reply("quantum-ai-xpc-peer-authorized")
    }

    func issueFounderApproval(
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
        let activeKey = signingKey
        signingKeyLock.unlock()
        guard let signature = try? activeKey.signature(for: Data(canonical.utf8)) else {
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

    func beginDashboardSession(reply: @escaping (Data) -> Void) {
        // Each host/backend session receives a fresh key. Any request proof
        // from an older dashboard process becomes invalid after restart.
        signingKeyLock.lock()
        signingKey = Curve25519.Signing.PrivateKey()
        let publicKey = signingKey.publicKey.rawRepresentation
        signingKeyLock.unlock()
        reply(publicKey)
    }


    func keychainGet(
        service: String,
        account: String,
        reply: @escaping (String?, String?) -> Void
    ) {
        guard isApprovedKeychainRecord(service: service, account: account) else {
            reply(nil, "keychain_record_not_allowlisted")
            return
        }
        var query = keychainQuery(service: service, account: account)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &item)
        if status == errSecItemNotFound {
            reply(nil, nil)
            return
        }
        guard status == errSecSuccess,
              let data = item as? Data,
              let value = String(data: data, encoding: .utf8) else {
            reply(nil, "keychain_read_failed_\(status)")
            return
        }
        reply(value, nil)
    }

    func keychainSet(
        service: String,
        account: String,
        value: String,
        reply: @escaping (Bool, String?) -> Void
    ) {
        guard isApprovedKeychainRecord(service: service, account: account),
              value.utf8.count <= 65_536 else {
            reply(false, "keychain_record_not_allowlisted_or_value_too_large")
            return
        }
        let data = Data(value.utf8)
        let query = keychainQuery(service: service, account: account)
        let update: [String: Any] = [kSecValueData as String: data]
        let updateStatus = SecItemUpdate(query as CFDictionary, update as CFDictionary)
        if updateStatus == errSecSuccess {
            reply(true, nil)
            return
        }
        guard updateStatus == errSecItemNotFound else {
            reply(false, "keychain_update_failed_\(updateStatus)")
            return
        }
        var insertion = query
        insertion[kSecValueData as String] = data
        let addStatus = SecItemAdd(insertion as CFDictionary, nil)
        guard addStatus == errSecSuccess else {
            reply(false, "keychain_add_failed_\(addStatus)")
            return
        }
        reply(true, nil)
    }

    func keychainDelete(
        service: String,
        account: String,
        reply: @escaping (Bool, String?) -> Void
    ) {
        guard isApprovedKeychainRecord(service: service, account: account) else {
            reply(false, "keychain_record_not_allowlisted")
            return
        }
        let status = SecItemDelete(keychainQuery(service: service, account: account) as CFDictionary)
        if status == errSecItemNotFound {
            reply(false, "not_found")
            return
        }
        guard status == errSecSuccess else {
            reply(false, "keychain_delete_failed_\(status)")
            return
        }
        reply(true, nil)
    }

    func authorizeRequest(
        method: String,
        target: String,
        body: Data,
        reply: @escaping (String?) -> Void
    ) {
        guard validRequestTarget(target, method: method),
              body.count <= 16_384,
              (method != "GET" || body.isEmpty)
        else {
            reply(nil)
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
            reply(nil)
            return
        }
        signingKeyLock.lock()
        let activeKey = signingKey
        signingKeyLock.unlock()
        guard let signature = try? activeKey.signature(for: message) else {
            reply(nil)
            return
        }

        let envelope: [String: Any] = [
            "v": 1,
            "ts": issuedAt,
            "nonce": base64URL(nonce),
            "sig": base64URL(signature),
        ]
        guard let json = try? JSONSerialization.data(withJSONObject: envelope, options: [.sortedKeys]) else {
            reply(nil)
            return
        }
        reply(base64URL(json))
    }
}

final class ListenerDelegate: NSObject, NSXPCListenerDelegate {
    private let broker = Broker()

    func listener(
        _ listener: NSXPCListener,
        shouldAcceptNewConnection newConnection: NSXPCConnection
    ) -> Bool {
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
            listener.setConnectionCodeSigningRequirement(trustedClientRequirement)
            let delegate = ListenerDelegate()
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
