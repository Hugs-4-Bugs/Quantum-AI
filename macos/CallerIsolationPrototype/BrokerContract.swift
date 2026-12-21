import Foundation

@objc public protocol QuantumXPCBrokerProtocol {
    func healthCheck(reply: @escaping (String) -> Void)
    func verificationPublicKey(reply: @escaping (Data) -> Void)
    func authorizeRequest(
        method: String,
        target: String,
        body: Data,
        reply: @escaping (String?) -> Void
    )
}
