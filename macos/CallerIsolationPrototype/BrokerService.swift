import Foundation

final class Broker: NSObject, QuantumXPCBrokerProtocol {
    func healthCheck(reply: @escaping (String) -> Void) {
        reply("quantum-ai-xpc-peer-authorized")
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
        guard CommandLine.arguments.count == 3 else {
            fail("expected MACH_SERVICE_NAME and TRUSTED_CLIENT_REQUIREMENT")
        }

        if #available(macOS 13.0, *) {
            let serviceName = CommandLine.arguments[1]
            let trustedClientRequirement = CommandLine.arguments[2]
            let listener = NSXPCListener(machServiceName: serviceName)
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
