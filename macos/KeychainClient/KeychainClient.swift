import Darwin
import Foundation
import QuantumAIContract
import Security


private func processPath(_ pid: pid_t) -> String? {
    // PROC_PIDPATHINFO_MAXSIZE is a C macro unavailable to Swift on the
    // macOS SDK; MAXPATHLEN is likewise macro-backed. Keep a conservative,
    // bounded path buffer large enough for proc_pidpath's documented output.
    let maximumPathBytes = 4 * 1024
    var buffer = [CChar](repeating: 0, count: maximumPathBytes)
    let count = proc_pidpath(pid, &buffer, UInt32(buffer.count))
    guard count > 0 else { return nil }
    return String(cString: buffer)
}

private func parentProcessID(_ pid: pid_t) -> pid_t? {
    var info = proc_bsdinfo()
    let size = Int32(MemoryLayout<proc_bsdinfo>.size)
    let count = proc_pidinfo(pid, PROC_PIDTBSDINFO, 0, &info, size)
    guard count == size, info.pbi_ppid > 0 else { return nil }
    return pid_t(info.pbi_ppid)
}

private func hasCodeIdentity(_ pid: pid_t, requirement: String) -> Bool {
    guard pid > 0,
          let secRequirement = try? createRequirement(requirement)
    else { return false }

    let attributes: [String: Any] = [
        kSecGuestAttributePid as String: NSNumber(value: pid)
    ]
    var guest: SecCode?
    guard SecCodeCopyGuestWithAttributes(
        nil,
        attributes as CFDictionary,
        SecCSFlags(),
        &guest
    ) == errSecSuccess, let guest else { return false }

    return SecCodeCheckValidity(guest, SecCSFlags(), secRequirement) == errSecSuccess
}

private func createRequirement(_ text: String) throws -> SecRequirement {
    var requirement: SecRequirement?
    let status = SecRequirementCreateWithString(text as CFString, SecCSFlags(), &requirement)
    guard status == errSecSuccess, let requirement else {
        throw NSError(domain: NSOSStatusErrorDomain, code: Int(status))
    }
    return requirement
}

private func hasSelfCodeIdentity(_ requirement: String) -> Bool {
    guard let secRequirement = try? createRequirement(requirement) else { return false }
    var selfCode: SecCode?
    guard SecCodeCopySelf(SecCSFlags(), &selfCode) == errSecSuccess,
          let selfCode else { return false }
    return SecCodeCheckValidity(selfCode, SecCSFlags(), secRequirement) == errSecSuccess
}

private func validateQuantumAIProcessChain(
    backendRequirement: String,
    hostRequirement: String,
    helperRequirement: String
) -> Bool {
    let helperURL = URL(fileURLWithPath: CommandLine.arguments[0])
        .resolvingSymlinksInPath().standardizedFileURL
    let helpersDirectory = helperURL.deletingLastPathComponent()
    let contentsDirectory = helpersDirectory.deletingLastPathComponent()
    let appRoot = contentsDirectory.deletingLastPathComponent()
    let expectedHelper = helpersDirectory.appendingPathComponent("QuantumAIKeychainClient")
    let expectedBackend = helpersDirectory.appendingPathComponent("QuantumAIBackend")
    let expectedHost = contentsDirectory.appendingPathComponent("MacOS/QuantumAIHost")

    guard helperURL.path == expectedHelper.standardizedFileURL.path,
          helpersDirectory.lastPathComponent == "Helpers",
          contentsDirectory.lastPathComponent == "Contents",
          appRoot.pathExtension == "app",
          hasSelfCodeIdentity(helperRequirement) else { return false }

    let backendPID = getppid()
    guard let hostPID = parentProcessID(backendPID),
          let backendPath = processPath(backendPID),
          let hostPath = processPath(hostPID) else { return false }

    guard URL(fileURLWithPath: backendPath).resolvingSymlinksInPath().standardizedFileURL.path
            == expectedBackend.standardizedFileURL.path,
          URL(fileURLWithPath: hostPath).resolvingSymlinksInPath().standardizedFileURL.path
            == expectedHost.standardizedFileURL.path,
          hasCodeIdentity(backendPID, requirement: backendRequirement),
          hasCodeIdentity(hostPID, requirement: hostRequirement) else {
        return false
    }
    return true
}

func fail(_ message: String, code: Int32 = 1) -> Never {
    fputs("Quantum-AI Keychain client: \(message)\n", stderr)
    exit(code)
}

@main
struct QuantumAIKeychainClientMain {
    static func main() {
        guard CommandLine.arguments.count == 9 else {
            fail("expected SERVICE_NAME BROKER_REQUIREMENT HOST_REQUIREMENT BACKEND_REQUIREMENT HELPER_REQUIREMENT OPERATION KEYCHAIN_SERVICE ACCOUNT", code: 64)
        }
        let serviceName = CommandLine.arguments[1]
        let brokerRequirement = CommandLine.arguments[2]
        let hostRequirement = CommandLine.arguments[3]
        let backendRequirement = CommandLine.arguments[4]
        let helperRequirement = CommandLine.arguments[5]
        let operation = CommandLine.arguments[6]
        let keychainService = CommandLine.arguments[7]
        let account = CommandLine.arguments[8]

        fputs("Quantum-AI Keychain client: validating signed host/backend/helper process chain.\\n", stderr)
        guard validateQuantumAIProcessChain(
            backendRequirement: backendRequirement,
            hostRequirement: hostRequirement,
            helperRequirement: helperRequirement
        ) else {
            fail("Keychain access is permitted only to the signed Quantum-AI backend launched by the signed Quantum-AI host", code: 77)
        }

        guard ["get", "set", "delete"].contains(operation) else {
            fail("unsupported Keychain operation", code: 64)
        }
        let value: String?
        if operation == "set" {
            let data = FileHandle.standardInput.readDataToEndOfFile()
            guard data.count <= 65_536, let decoded = String(data: data, encoding: .utf8) else {
                fail("Keychain value is not valid UTF-8 or exceeds the size limit", code: 64)
            }
            value = decoded
        } else {
            value = nil
        }

        fputs("Quantum-AI Keychain client: process chain accepted; connecting to helper-only XPC service.\\n", stderr)
        let connection = NSXPCConnection(serviceName: serviceName)
        if #available(macOS 13.0, *) {
            connection.setCodeSigningRequirement(brokerRequirement)
        } else {
            fail("macOS 13 or newer is required for XPC peer identity validation", code: 78)
        }
        connection.remoteObjectInterface = NSXPCInterface(with: QuantumAIKeychainBrokerProtocol.self)
        connection.resume()

        let semaphore = DispatchSemaphore(value: 0)
        var output: [String: Any] = ["ok": false]
        var completed = false
        let finish: ([String: Any]) -> Void = { result in
            guard !completed else { return }
            completed = true
            output = result
            semaphore.signal()
        }
        let proxy = connection.remoteObjectProxyWithErrorHandler { error in
            fputs("Quantum-AI Keychain client: XPC connection error: \\(String(describing: error)).\\n", stderr)
            finish(["ok": false, "error": "xpc_connection_failed"])
        } as? QuantumAIKeychainBrokerProtocol
        guard let proxy else {
            connection.invalidate()
            fail("XPC broker proxy is unavailable", code: 78)
        }

        switch operation {
        case "get":
            proxy.keychainGet(service: keychainService, account: account) { storedValue, error in
                if let error {
                    finish(["ok": false, "error": error])
                } else if let storedValue {
                    finish(["ok": true, "found": true, "value": storedValue])
                } else {
                    finish(["ok": true, "found": false])
                }
            }
        case "set":
            proxy.keychainSet(
                service: keychainService,
                account: account,
                value: value ?? ""
            ) { success, error in
                finish(success ? ["ok": true] : ["ok": false, "error": error ?? "keychain_set_failed"])
            }
        case "delete":
            proxy.keychainDelete(service: keychainService, account: account) { success, error in
                finish(success ? ["ok": true] : ["ok": false, "error": error ?? "keychain_delete_failed"])
            }
        default:
            finish(["ok": false, "error": "unsupported_operation"])
        }

        if semaphore.wait(timeout: .now() + 8) != .success {
            connection.invalidate()
            fail("XPC Keychain request timed out after 8 seconds", code: 124)
        }
        connection.invalidate()
        guard JSONSerialization.isValidJSONObject(output),
              let data = try? JSONSerialization.data(withJSONObject: output, options: [.sortedKeys]),
              let text = String(data: data, encoding: .utf8) else {
            fail("could not encode Keychain response")
        }
        print(text)
        if (output["ok"] as? Bool) != true {
            exit(2)
        }
    }
}
