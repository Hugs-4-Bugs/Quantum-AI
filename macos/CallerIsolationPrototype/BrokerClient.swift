import CryptoKit
import Foundation
import QuantumAIContract

enum ExpectedResult {
    case allow
    case deny
    case proof
    case approval
    case staleSession
}

#if ROGUE_CLIENT
private let callerBuildVariant = "rogue"
#else
private let callerBuildVariant = "trusted"
#endif

private func encodeBase64URL(_ data: Data) -> String {
    data.base64EncodedString()
        .replacingOccurrences(of: "+", with: "-")
        .replacingOccurrences(of: "/", with: "_")
        .replacingOccurrences(of: "=", with: "")
}

private func decodeBase64URL(_ value: String) -> Data? {
    var encoded = value
        .replacingOccurrences(of: "-", with: "+")
        .replacingOccurrences(of: "_", with: "/")
    encoded += String(repeating: "=", count: (4 - encoded.count % 4) % 4)
    return Data(base64Encoded: encoded)
}

private func verifyNativeProof(_ envelopeValue: String, publicKeyData: Data) -> Bool {
    guard let envelopeData = decodeBase64URL(envelopeValue),
          let envelope = try? JSONSerialization.jsonObject(with: envelopeData) as? [String: Any],
          let version = envelope["v"] as? Int, version == 1,
          let issuedAt = envelope["ts"] as? Int,
          let nonceText = envelope["nonce"] as? String,
          let signatureText = envelope["sig"] as? String,
          let nonce = decodeBase64URL(nonceText), nonce.count == 16,
          let signature = decodeBase64URL(signatureText), signature.count == 64,
          let publicKey = try? Curve25519.Signing.PublicKey(rawRepresentation: publicKeyData)
    else { return false }

    let body = (try? JSONSerialization.data(withJSONObject: ["scope": "mail"], options: [.sortedKeys])) ?? Data()
    let digest = Data(SHA256.hash(data: body)).map { String(format: "%02x", $0) }.joined()
    let canonical = [
        "quantum-ai-dashboard-request-v1",
        "POST",
        "/api/refresh?source=bridge-proof-test",
        digest,
        String(issuedAt),
        nonceText,
    ].joined(separator: "\n")
    guard let message = canonical.data(using: .utf8) else { return false }
    guard publicKey.isValidSignature(signature, for: message) else { return false }

    let altered = canonical.replacingOccurrences(of: "/api/refresh", with: "/api/attendance/revoke")
    return !publicKey.isValidSignature(signature, for: Data(altered.utf8))
}

func fail(_ message: String, code: Int32 = 1) -> Never {
    fputs("Quantum-AI XPC client: \(message)\n", stderr)
    exit(code)
}

@main
struct BrokerClientMain {
    static func main() {
        guard CommandLine.arguments.count == 4 || CommandLine.arguments.count == 5 else {
            fail("expected MACH_SERVICE_NAME, TRUSTED_SERVER_REQUIREMENT and allow|deny|proof|approval|stale-session [SESSION_ID]")
        }

        if #available(macOS 13.0, *) {
            let serviceName = CommandLine.arguments[1]
            let trustedServerRequirement = CommandLine.arguments[2]
            let expected: ExpectedResult
            switch CommandLine.arguments[3] {
            case "allow": expected = .allow
            case "deny": expected = .deny
            case "proof": expected = .proof
            case "approval": expected = .approval
            case "stale-session": expected = .staleSession
            default: fail("expected result must be allow, deny, proof, approval or stale-session")
            }

            let connection = NSXPCConnection(machServiceName: serviceName, options: [])
            connection.setCodeSigningRequirement(trustedServerRequirement)
            connection.remoteObjectInterface = NSXPCInterface(with: QuantumXPCBrokerProtocol.self)
            connection.resume()

            let semaphore = DispatchSemaphore(value: 0)
            var response: String?
            var publicKey: Data?
            var approvalData: Data?
            var didRotateSessionKey = false
            var sessionIDForOutput: String?
            var connectionError: NSError?
            let proxy = connection.remoteObjectProxyWithErrorHandler { error in
                connectionError = error as NSError
                semaphore.signal()
            } as? QuantumXPCBrokerProtocol

            guard let proxy else {
                connection.invalidate()
                fail("could not construct the XPC proxy")
            }

            switch expected {
            case .allow, .deny:
                proxy.healthCheck { value in
                    response = value
                    semaphore.signal()
                }
            case .proof:
                let firstSessionID = UUID().uuidString.lowercased()
                let activeSessionID = UUID().uuidString.lowercased()
                sessionIDForOutput = activeSessionID
                proxy.beginDashboardSession(sessionID: firstSessionID) { firstKey in
                    proxy.beginDashboardSession(sessionID: activeSessionID) { key in
                        publicKey = key
                        didRotateSessionKey = firstKey != key
                        let body = (try? JSONSerialization.data(withJSONObject: ["scope": "mail"], options: [.sortedKeys])) ?? Data()
                        proxy.authorizeRequest(
                            sessionID: activeSessionID,
                            method: "POST",
                            target: "/api/refresh?source=bridge-proof-test",
                            body: body
                        ) { value, error in
                            response = value
                            if let error {
                                connectionError = NSError(domain: "QuantumAI.XPC", code: 1, userInfo: [NSLocalizedDescriptionKey: error])
                            }
                            semaphore.signal()
                        }
                    }
                }
            case .approval:
                let sessionID = UUID().uuidString.lowercased()
                proxy.beginDashboardSession(sessionID: sessionID) { key in
                    publicKey = key
                    proxy.issueFounderApproval(
                        sessionID: sessionID,
                        meetingID: "ci-meeting-probe",
                        commitmentType: "pricing",
                        actionSummary: "Offer up to USD 500 discount."
                    ) { receipt in
                        approvalData = receipt
                        semaphore.signal()
                    }
                }
            case .staleSession:
                guard CommandLine.arguments.count == 5 else {
                    fail("stale-session requires a previously issued SESSION_ID")
                }
                let sessionID = CommandLine.arguments[4]
                let body = (try? JSONSerialization.data(withJSONObject: ["scope": "mail"], options: [.sortedKeys])) ?? Data()
                proxy.authorizeRequest(
                    sessionID: sessionID,
                    method: "POST",
                    target: "/api/refresh?source=bridge-proof-test",
                    body: body
                ) { value, error in
                    response = value
                    if let error {
                        connectionError = NSError(domain: "QuantumAI.XPC", code: 1, userInfo: [NSLocalizedDescriptionKey: error])
                    }
                    semaphore.signal()
                }
            }

            let waitResult = semaphore.wait(timeout: .now() + 5)
            connection.invalidate()
            guard waitResult == .success else {
                fail("timed out waiting for the XPC result", code: 124)
            }

            switch expected {
            case .allow:
                guard response?.hasPrefix("quantum-ai-xpc-peer-authorized") == true else {
                    fail("trusted client did not receive the broker response; error=\(String(describing: connectionError))")
                }
                print("PASS: \(callerBuildVariant) signed client was accepted by the XPC broker (\(response ?? "no response"))")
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
            case .proof:
                guard didRotateSessionKey, let response, let publicKey,
                      verifyNativeProof(response, publicKeyData: publicKey)
                else {
                    fail("broker did not produce a valid request-bound Ed25519 proof")
                }
                print("PASS: a new dashboard session rotated the broker Ed25519 key")
                print("PASS: XPC broker issued a fresh Ed25519 proof bound to method, target and body; a modified target failed verification")
                guard let sessionIDForOutput else {
                    fail("broker proof omitted its dashboard session identifier")
                }
                let proofPayload: [String: String] = [
                    "session_id": sessionIDForOutput,
                    "public_key": encodeBase64URL(publicKey),
                    "authorization": response,
                ]
                if let proofData = try? JSONSerialization.data(withJSONObject: proofPayload, options: [.sortedKeys]),
                   let proofText = String(data: proofData, encoding: .utf8) {
                    print("PROOF_JSON:\(proofText)")
                } else {
                    fail("could not serialize the native proof interoperability fixture")
                }
                exit(0)
            case .approval:
                guard let publicKey, let approvalData,
                      (try? JSONSerialization.jsonObject(with: approvalData) as? [String: Any]) != nil,
                      let receiptText = String(data: approvalData, encoding: .utf8) else {
                    fail("broker did not issue a native founder approval receipt")
                }
                let approvalPayload: [String: String] = [
                    "public_key": encodeBase64URL(publicKey),
                    "receipt": receiptText,
                ]
                if let proofData = try? JSONSerialization.data(withJSONObject: approvalPayload, options: [.sortedKeys]),
                   let proofText = String(data: proofData, encoding: .utf8) {
                    print("APPROVAL_JSON:\(proofText)")
                } else {
                    fail("could not serialize the native approval interoperability fixture")
                }
                exit(0)
            case .staleSession:
                guard response == nil, connectionError?.localizedDescription == "session_not_found" else {
                    fail("broker accepted a stale session after restart")
                }
                print("PASS: broker rejected the pre-crash dashboard session ID")
                exit(0)
            }
        } else {
            fail("macOS 13 or newer is required for peer code-signing enforcement", code: 78)
        }
    }
}
