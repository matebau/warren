// swift-tools-version: 5.9
// The swift-tools-version declares the minimum version of Swift required to build this package.

import PackageDescription

// Swift Package Manager layout from `flutter create --template=plugin --platforms=ios`.
// The podspec (../warren_health_connect.podspec) compiles the same single source
// file, so CocoaPods and SPM builds stay identical.
let package = Package(
    name: "warren_health_connect",
    platforms: [
        .iOS("15.0")
    ],
    products: [
        .library(name: "warren-health-connect", targets: ["warren_health_connect"])
    ],
    dependencies: [
        .package(name: "FlutterFramework", path: "../FlutterFramework")
    ],
    targets: [
        .target(
            name: "warren_health_connect",
            dependencies: [
                .product(name: "FlutterFramework", package: "FlutterFramework")
            ],
            linkerSettings: [
                .linkedFramework("HealthKit")
            ]
        )
    ]
)
