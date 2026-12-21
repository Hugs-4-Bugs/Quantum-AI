import Foundation
import QuantumAIContract

func fail(_ message: String, code: Int32 = 1) -> Never {
    fputs("Quantum-AI Keychain client: \(message)\\n", stderr)
    exit(code)
}

@main
struct QuantumAIKeychainClientMain {
    static func main() {
        guard CommandLine.arguments.count == 6 else {
            fail("expected SERVICE_NAME TRUSTED_BROKER_REQUIREMENT OPERATION KEYCHAIN_SERVICE ACCOUNT", code: 64)
        }
        let serviceName = CommandLine.arguments[1]
        let brokerRequirement = CommandLine.arguments[2]
        let operation = CommandLine.arguments[3]
        let keychainService = CommandLine.arguments[4]
        let account = CommandLine.arguments[5]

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

        let connection = NSXPCConnection(machServiceName: serviceName, options: [])
        if #available(macOS 13.0, *) {
            connection.setCodeSigningRequirement(brokerRequirement)
        } else {
            fail("macOS 13 or newer is required for XPC peer identity validation", code: 78)
        }
        connection.remoteObjectInterface = NSXPCInterface(with: QuantumXPCBrokerProtocol.self)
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
        let proxy = connection.remoteObjectProxyWithErrorHandler { _ in
            finish(["ok": false, "error": "xpc_connection_failed"])
        } as? QuantumXPCBrokerProtocol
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
            fail("XPC Keychain request timed out", code: 124)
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
