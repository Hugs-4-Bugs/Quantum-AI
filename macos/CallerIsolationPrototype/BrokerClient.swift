import Foundation

enum ExpectedResult {
    case allow
    case deny
}

#if ROGUE_CLIENT
private let callerBuildVariant = "rogue"
#else
private let callerBuildVariant = "trusted"
#endif

func fail(_ message: String, code: Int32 = 1) -> Never {
    fputs("Quantum-AI XPC client: \(message)\n", stderr)
    exit(code)
}

@main
struct BrokerClientMain {
    static func main() {
        guard CommandLine.arguments.count == 4 else {
            fail("expected MACH_SERVICE_NAME, TRUSTED_SERVER_REQUIREMENT and allow|deny")
        }

        if #available(macOS 13.0, *) {
            let serviceName = CommandLine.arguments[1]
            let trustedServerRequirement = CommandLine.arguments[2]
            let expected: ExpectedResult
            switch CommandLine.arguments[3] {
            case "allow": expected = .allow
            case "deny": expected = .deny
            default: fail("expected result must be allow or deny")
            }

            let connection = NSXPCConnection(machServiceName: serviceName, options: [])
            connection.setCodeSigningRequirement(trustedServerRequirement)
            connection.remoteObjectInterface = NSXPCInterface(with: QuantumXPCBrokerProtocol.self)
            connection.resume()

            let semaphore = DispatchSemaphore(value: 0)
            var response: String?
            var connectionError: NSError?
            let proxy = connection.remoteObjectProxyWithErrorHandler { error in
                connectionError = error as NSError
                semaphore.signal()
            } as? QuantumXPCBrokerProtocol

            guard let proxy else {
                connection.invalidate()
                fail("could not construct the XPC proxy")
            }

            proxy.healthCheck { value in
                response = value
                semaphore.signal()
            }

            let waitResult = semaphore.wait(timeout: .now() + 5)
            connection.invalidate()
            guard waitResult == .success else {
                fail("timed out waiting for the XPC result", code: 124)
            }

            switch expected {
            case .allow:
                guard response == "quantum-ai-xpc-peer-authorized" else {
                    fail("trusted client did not receive the broker response; error=\(String(describing: connectionError))")
                }
                print("PASS: \(callerBuildVariant) signed client was accepted by the XPC broker")
                exit(0)
            case .deny:
                guard response == nil, let error = connectionError else {
                    fail("untrusted same-user client received a broker response")
                }
                let peerRejected = error.code == NSXPCConnectionCodeSigningRequirementFailure
                    || (error.domain == NSCocoaErrorDomain && error.code == 4097)
                guard peerRejected else {
                    fail("connection failed for an unexpected reason (domain=\(error.domain), code=\(error.code), error=\(error.localizedDescription), userInfo=\(error.userInfo))")
                }
                print("PASS: \(callerBuildVariant) same-user client received no XPC response and its peer connection was rejected (domain=\(error.domain), code=\(error.code))")
                exit(0)
            }
        } else {
            fail("macOS 13 or newer is required for peer code-signing enforcement", code: 78)
        }
    }
}
