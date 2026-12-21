import Foundation

@objc public protocol QuantumXPCBrokerProtocol {
    func healthCheck(reply: @escaping (String) -> Void)
    func beginDashboardSession(reply: @escaping (Data) -> Void)
    func authorizeRequest(
        method: String,
        target: String,
        body: Data,
        reply: @escaping (String?) -> Void
    )
    func issueFounderApproval(
        meetingID: String,
        commitmentType: String,
        actionSummary: String,
        reply: @escaping (Data?) -> Void
    )
}

@objc public protocol QuantumAIKeychainBrokerProtocol {
    func keychainGet(
        service: String,
        account: String,
        reply: @escaping (String?, String?) -> Void
    )
    func keychainSet(
        service: String,
        account: String,
        value: String,
        reply: @escaping (Bool, String?) -> Void
    )
    func keychainDelete(
        service: String,
        account: String,
        reply: @escaping (Bool, String?) -> Void
    )
}
