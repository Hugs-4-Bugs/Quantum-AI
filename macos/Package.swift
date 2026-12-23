// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "QuantumAIApp",
    platforms: [.macOS(.v13)],
    products: [
        .executable(name: "QuantumAIHost", targets: ["QuantumAIHost"]),
        .executable(name: "QuantumAIBroker", targets: ["QuantumAIBroker"]),
        .executable(name: "QuantumAIKeychainBroker", targets: ["QuantumAIKeychainBroker"]),
        .executable(name: "QuantumAIKeychainClient", targets: ["QuantumAIKeychainClient"]),
        .library(name: "QuantumAIContract", type: .dynamic, targets: ["QuantumAIContract"]),
    ],
    targets: [
        .target(
            name: "QuantumAIContract",
            path: "Shared",
            sources: ["BrokerContract.swift"]
        ),
        .executableTarget(
            name: "QuantumAIHost",
            dependencies: ["QuantumAIContract"],
            path: "DashboardHostPrototype",
            exclude: ["README.md", "Web"],
            sources: ["DashboardHost.swift"],
            linkerSettings: [
                .linkedFramework("AppKit"),
                .linkedFramework("WebKit"),
                .unsafeFlags(["-Xlinker", "-rpath", "-Xlinker", "@executable_path/../Frameworks"]),
            ]
        ),
        .executableTarget(
            name: "QuantumAIBroker",
            dependencies: ["QuantumAIContract"],
            path: "CallerIsolationPrototype",
            exclude: ["BrokerClient.swift", "KeychainBrokerService.swift"],
            sources: ["BrokerService.swift"],
            linkerSettings: [
                .linkedFramework("Security"),
                .unsafeFlags(["-Xlinker", "-rpath", "-Xlinker", "@loader_path/../../../../Frameworks"]),
            ]
        ),
        .executableTarget(
            name: "QuantumAIKeychainBroker",
            dependencies: ["QuantumAIContract"],
            path: "CallerIsolationPrototype",
            exclude: ["BrokerClient.swift", "BrokerService.swift"],
            sources: ["KeychainBrokerService.swift"],
            linkerSettings: [
                .linkedFramework("Security"),
                .unsafeFlags(["-Xlinker", "-rpath", "-Xlinker", "@loader_path/../../../../Frameworks"]),
            ]
        ),
        .executableTarget(
            name: "QuantumAIKeychainClient",
            dependencies: ["QuantumAIContract"],
            path: "KeychainClient",
            sources: ["KeychainClient.swift"],
            linkerSettings: [
                .unsafeFlags(["-Xlinker", "-rpath", "-Xlinker", "@executable_path/../Frameworks"]),
            ]
        ),

    ]
)
