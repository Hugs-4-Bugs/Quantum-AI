import Foundation
import QuantumAIContract
import Security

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

final class KeychainBroker: NSObject, QuantumAIKeychainBrokerProtocol {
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
}

final class KeychainListenerDelegate: NSObject, NSXPCListenerDelegate {
    private let broker = KeychainBroker()
    private let trustedClientRequirement: String

    init(trustedClientRequirement: String) {
        self.trustedClientRequirement = trustedClientRequirement
        super.init()
    }

    func listener(
        _ listener: NSXPCListener,
        shouldAcceptNewConnection newConnection: NSXPCConnection
    ) -> Bool {
        // Apply the helper identity requirement to this connection before it
        // is resumed; the approval broker does not trust this helper.
        newConnection.setCodeSigningRequirement(trustedClientRequirement)
        newConnection.exportedInterface = NSXPCInterface(with: QuantumAIKeychainBrokerProtocol.self)
        newConnection.exportedObject = broker
        newConnection.invalidationHandler = {}
        newConnection.resume()
        return true
    }
}

func fail(_ message: String, code: Int32 = 1) -> Never {
    fputs("Quantum-AI Keychain XPC service: \(message)\n", stderr)
    exit(code)
}

@main
struct QuantumAIKeychainBrokerMain {
    static func main() {
        guard #available(macOS 13.0, *) else {
            fail("macOS 13 or newer is required for XPC peer identity enforcement", code: 78)
        }
        guard let requirement = Bundle.main.infoDictionary?["QuantumAITrustedClientRequirement"] as? String,
              !requirement.isEmpty,
              requirement != "UNCONFIGURED" else {
            fail("signed Keychain XPC service bundle has no trusted-helper code requirement", code: 78)
        }
        let listener = NSXPCListener.service()
        let delegate = KeychainListenerDelegate(trustedClientRequirement: requirement)
        listener.delegate = delegate
        listener.resume()
        withExtendedLifetime(delegate) {
            RunLoop.current.run()
        }
    }
}
