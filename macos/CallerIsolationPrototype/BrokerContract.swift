import Foundation

@objc public protocol QuantumXPCBrokerProtocol {
    func healthCheck(reply: @escaping (String) -> Void)
}
