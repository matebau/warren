import Flutter
import Foundation
import HealthKit

// Read-only Apple HealthKit bridge for Warren.
//
// It answers the SAME method channel and the SAME reply contract as the Android
// Health Connect plugin (android/.../WarrenHealthConnectPlugin.kt + HealthQuery.kt),
// so the Python side (contract.py, longitudinal.py, sleep_features.py) is shared.
//
// HealthKit -> contract mapping:
// - Source: HealthKit merges every app and device that shares with Apple Health,
//   so every value and session carries the single origin "com.apple.health"
//   (Python SourceMode.HEALTHKIT). Only source_mode "healthkit" is accepted;
//   "toolbox_only" is validated but otherwise ignored.
// - Access: HealthKit never reveals whether READ access was granted
//   (authorizationStatus(for:) only reflects write/share). We use
//   getRequestStatusForAuthorization: .unnecessary (the prompt was answered) is
//   reported as "ready", .shouldRequest as "denied" (= not asked yet), .unknown
//   as "error". A type the user switched off then simply reads as no data
//   ("empty"). There is no separate older-history grant: history is always
//   "ready" and requestHistoryPermission returns the snapshot.
// - HKHealthStore.isHealthDataAvailable() == false -> "unavailable".
// - Steps: HKStatisticsCollectionQuery, cumulativeSum, one-day intervals
//   anchored at local midnight (device time zone); value = rounded count.
//   Samples overlapping a day boundary are prorated by HealthKit.
// - Sleep day value: union of "asleep" samples (unspecified/core/deep/REM and
//   legacy asleep; inBed and awake excluded), clipped to each local day, whole
//   seconds. Health Connect's SLEEP_DURATION_TOTAL sums sleep SESSIONS minus
//   awake stages; here short awake gaps between asleep samples are not counted
//   and in-bed-only data (no asleep samples) yields no value.
// - Sleep sessions: asleep samples sorted by start and merged when the next one
//   starts within 30 minutes of the current end, so the Python wake-date logic
//   sees session-like intervals (short awakenings inside a night are included,
//   matching a Health Connect session). Same 7-day lookback as Kotlin.
// - Exercise: HKWorkout wall-clock intervals (start..end, pauses included),
//   unioned and clipped per local day. exercise_type is
//   HKWorkoutActivityType.rawValue, which is NOT the Health Connect code space.
// - Dates: [start_date, end_date) local days, end <= today, 1...30 days,
//   source-scoped reads no older than today - 90 days. Every reply is a
//   JSON-like map delivered on the main queue.
public class WarrenHealthConnectPlugin: NSObject, FlutterPlugin {
    static let channelName = "com.warren.healthconnect/steps"

    private let store = HKHealthStore()
    private var permissionInFlight = false

    public static func register(with registrar: FlutterPluginRegistrar) {
        let channel = FlutterMethodChannel(name: channelName, binaryMessenger: registrar.messenger())
        registrar.addMethodCallDelegate(WarrenHealthConnectPlugin(), channel: channel)
    }

    public func handle(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
        let request: BridgeRequest
        do {
            guard let parsed = try BridgeRequest(method: call.method, arguments: call.arguments) else {
                result(FlutterMethodNotImplemented)
                return
            }
            request = parsed
        } catch {
            result(Reply.status("invalid_input"))
            return
        }
        guard HKHealthStore.isHealthDataAvailable() else {
            result(Reply.status("unavailable"))
            return
        }
        let prompts = request.method == .requestPermissions
        if prompts {
            if permissionInFlight {
                result(Reply.status("error"))
                return
            }
            permissionInFlight = true
        }
        Task {
            let reply = await self.reply(to: request)
            DispatchQueue.main.async {
                if prompts {
                    self.permissionInFlight = false
                }
                result(reply)
            }
        }
    }

    // MARK: - Dispatch

    private func reply(to request: BridgeRequest) async -> [String: Any] {
        do {
            switch request.method {
            case .metricStatus:
                return await metricStatus(request.metrics)
            case .requestPermissions:
                var needed = false
                for metric in request.metrics {
                    let state = await grant(metric)
                    if state != "ready" {
                        needed = true
                    }
                }
                if needed {
                    try await requestAuthorization(request.metrics)
                }
                return await metricStatus(request.metrics)
            case .accessSnapshot, .requestHistoryPermission:
                return await accessSnapshot()
            case .read, .readAggregates:
                guard let window = request.window else { return Reply.status("error") }
                return await readHealth(
                    request.metrics, window: window, aggregatesOnly: request.method == .readAggregates
                )
            case .readSleepSessions:
                guard let window = request.window else { return Reply.status("error") }
                return try await readSleepSessions(window: window, authorizedStart: request.authorizedStart)
            }
        } catch {
            return Reply.status("error")
        }
    }

    // MARK: - Access

    /// "ready" once the read prompt for this metric was answered, "denied" before.
    private func grant(_ metric: HealthMetric) async -> String {
        await withCheckedContinuation { (continuation: CheckedContinuation<String, Never>) in
            store.getRequestStatusForAuthorization(toShare: [], read: metric.readTypes) { status, error in
                guard error == nil else {
                    continuation.resume(returning: "error")
                    return
                }
                switch status {
                case .unnecessary:
                    continuation.resume(returning: "ready")
                case .shouldRequest:
                    continuation.resume(returning: "denied")
                case .unknown:
                    continuation.resume(returning: "error")
                @unknown default:
                    continuation.resume(returning: "error")
                }
            }
        }
    }

    private func requestAuthorization(_ metrics: [HealthMetric]) async throws {
        var types = Set<HKObjectType>()
        for metric in metrics {
            types.formUnion(metric.readTypes)
        }
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            store.requestAuthorization(toShare: [], read: types) { _, error in
                if let error = error {
                    continuation.resume(throwing: error)
                } else {
                    continuation.resume()
                }
            }
        }
    }

    private func metricStatus(_ metrics: [HealthMetric]) async -> [String: Any] {
        var states: [String: String] = [:]
        for metric in metrics {
            states[metric.rawValue] = await grant(metric)
        }
        var reply = Reply.status("ok")
        reply["metrics"] = states
        return reply
    }

    private func accessSnapshot() async -> [String: Any] {
        var states: [String: String] = [:]
        for metric in HealthMetric.allCases {
            let state = await grant(metric)
            guard state == "ready" || state == "denied" else { return Reply.status("error") }
            states[metric.rawValue] = state
        }
        let now = Date()
        let clock = LocalClock(now: now)
        var reply = Reply.status("ok")
        reply["history"] = "ready"
        reply["timezone"] = clock.zoneID
        reply["today"] = clock.dayString(clock.today)
        reply["basic_start"] = clock.dayString(clock.basicStart(now: now))
        reply["metrics"] = states
        return reply
    }

    // MARK: - Daily reads

    private func readHealth(
        _ metrics: [HealthMetric], window: HealthWindow, aggregatesOnly: Bool
    ) async -> [String: Any] {
        var rows: [String: Any] = [:]
        for metric in metrics {
            rows[metric.rawValue] = await readMetric(metric, window: window, aggregatesOnly: aggregatesOnly)
        }
        var reply = Reply.status("ok")
        reply["timezone"] = window.clock.zoneID
        reply["start_date"] = window.clock.dayString(window.start)
        reply["end_date"] = window.clock.dayString(window.end)
        reply["metrics"] = rows
        return reply
    }

    private func readMetric(_ metric: HealthMetric, window: HealthWindow, aggregatesOnly: Bool) async -> [String: Any] {
        switch await grant(metric) {
        case "ready":
            break
        case "denied":
            return metric.failure("denied")
        default:
            return metric.failure("error")
        }
        do {
            var values: [Date: Int] = [:]
            var sessions: [SessionValue] = []
            switch metric {
            case .steps:
                values = try await dailySteps(window)
            case .sleep:
                // A one-day margin lets a night that crosses the window edge merge whole.
                let intervals = try await asleepIntervals(
                    from: window.start.addingTimeInterval(-Bridge.day), to: window.end.addingTimeInterval(Bridge.day)
                )
                values = dailySeconds(intervals, window: window)
                if !aggregatesOnly {
                    sessions = groupSleep(intervals)
                        .filter { $0.start < window.end && $0.end > window.start }
                        .compactMap { SessionValue(start: $0.start, end: $0.end, exerciseType: nil) }
                }
            case .exercise:
                let workouts = try await samples(of: HKObjectType.workoutType(), from: window.start, to: window.end)
                    .compactMap { $0 as? HKWorkout }
                    .filter { $0.endDate > $0.startDate }
                values = dailySeconds(workouts.map { Interval(start: $0.startDate, end: $0.endDate) }, window: window)
                if !aggregatesOnly {
                    sessions = workouts.compactMap {
                        SessionValue(
                            start: $0.startDate, end: $0.endDate, exerciseType: Int($0.workoutActivityType.rawValue)
                        )
                    }
                }
            }
            sessions.sort {
                ($0.start, $0.end, $0.exerciseType ?? -1) < ($1.start, $1.end, $1.exerciseType ?? -1)
            }
            var present = !sessions.isEmpty
            let days: [[String: Any]] = window.days.map { day -> [String: Any] in
                let key = window.clock.dayString(day)
                if let value = values[day] {
                    present = true
                    return ["date": key, "value": value, "sources": [Bridge.origin]]
                }
                return ["date": key, "value": NSNull(), "sources": [String]()]
            }
            return [
                "status": present ? "ok" : "empty", "unit": metric.unit,
                "days": days, "sessions": sessions.map { $0.wire },
            ]
        } catch {
            if Bridge.isHealthKitError(error, .errorAuthorizationNotDetermined)
                || Bridge.isHealthKitError(error, .errorAuthorizationDenied) {
                return metric.failure("denied")
            }
            return metric.failure("error")
        }
    }

    private func dailySteps(_ window: HealthWindow) async throws -> [Date: Int] {
        guard let type = HKObjectType.quantityType(forIdentifier: .stepCount) else { throw BridgeError.unsupported }
        let predicate = HKQuery.predicateForSamples(withStart: window.start, end: window.end, options: [])
        let clock = window.clock
        return try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<[Date: Int], Error>) in
            let query = HKStatisticsCollectionQuery(
                quantityType: type, quantitySamplePredicate: predicate, options: .cumulativeSum,
                anchorDate: window.start, intervalComponents: DateComponents(day: 1)
            )
            query.initialResultsHandler = { _, collection, error in
                if let error = error {
                    if Bridge.isHealthKitError(error, .errorNoData) {
                        continuation.resume(returning: [:])
                    } else {
                        continuation.resume(throwing: error)
                    }
                    return
                }
                var values: [Date: Int] = [:]
                collection?.enumerateStatistics(from: window.start, to: window.end) { statistics, _ in
                    guard let sum = statistics.sumQuantity() else { return }
                    let steps = sum.doubleValue(for: HKUnit.count())
                    guard steps.isFinite, steps >= 0 else { return }
                    values[clock.calendar.startOfDay(for: statistics.startDate)] = Int(steps.rounded())
                }
                continuation.resume(returning: values)
            }
            store.execute(query)
        }
    }

    private func samples(of type: HKSampleType, from start: Date, to end: Date) async throws -> [HKSample] {
        // No options: match every sample that overlaps [start, end].
        let predicate = HKQuery.predicateForSamples(withStart: start, end: end, options: [])
        let order = NSSortDescriptor(key: HKSampleSortIdentifierStartDate, ascending: true)
        return try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<[HKSample], Error>) in
            let query = HKSampleQuery(
                sampleType: type, predicate: predicate, limit: HKObjectQueryNoLimit, sortDescriptors: [order]
            ) { _, results, error in
                if let error = error {
                    if Bridge.isHealthKitError(error, .errorNoData) {
                        continuation.resume(returning: [])
                    } else {
                        continuation.resume(throwing: error)
                    }
                    return
                }
                continuation.resume(returning: results ?? [])
            }
            store.execute(query)
        }
    }

    private func asleepIntervals(from start: Date, to end: Date) async throws -> [Interval] {
        guard let type = HKObjectType.categoryType(forIdentifier: .sleepAnalysis) else { throw BridgeError.unsupported }
        let asleep = Bridge.asleepValues
        return try await samples(of: type, from: start, to: end).compactMap { sample -> Interval? in
            guard let category = sample as? HKCategorySample, asleep.contains(category.value),
                  category.endDate > category.startDate else { return nil }
            return Interval(start: category.startDate, end: category.endDate)
        }
    }

    // MARK: - Raw sleep sessions (derived wake-date features)

    private func readSleepSessions(window: HealthWindow, authorizedStart: Date?) async throws -> [String: Any] {
        let clock = window.clock
        guard LocalClock().sameDay(as: clock) else { return Reply.status("error") }
        switch await grant(.sleep) {
        case "ready":
            break
        case "denied":
            return Reply.status("denied")
        default:
            return Reply.status("error")
        }
        let asOf = Bridge.wholeSecond(Date())
        let requestedStart = window.start.addingTimeInterval(-Bridge.maxSleepSpan)
        var queryStart = requestedStart
        if let floor = authorizedStart {
            queryStart = max(requestedStart, max(floor, clock.basicStart(now: asOf)))
        }
        let queryEnd = window.end
        let coveredFrom = window.days.first { $0.addingTimeInterval(-Bridge.maxSleepSpan) >= queryStart } ?? window.end
        var sessions: [SessionValue] = []
        if coveredFrom != window.end {
            let intervals = try await asleepIntervals(
                from: queryStart.addingTimeInterval(-Bridge.day), to: min(queryEnd.addingTimeInterval(Bridge.day), asOf)
            )
            sessions = groupSleep(intervals)
                .compactMap { SessionValue(start: $0.start, end: $0.end, exerciseType: nil) }
                .filter { session in
                    session.start >= queryStart && session.start < queryEnd && session.end >= coveredFrom
                        && session.end <= asOf && session.end.timeIntervalSince(session.start) <= Bridge.maxSleepSpan
                }
                .sorted { ($0.start, $0.end) < ($1.start, $1.end) }
        }
        guard LocalClock().sameDay(as: clock) else { return Reply.status("error") }
        let status = coveredFrom == window.end ? "limited" : (sessions.isEmpty ? "empty" : "ok")
        var reply = Reply.status(status)
        reply["timezone"] = clock.zoneID
        reply["start_date"] = clock.dayString(window.start)
        reply["end_date"] = clock.dayString(window.end)
        reply["covered_from"] = clock.dayString(coveredFrom)
        reply["as_of"] = Bridge.isoUTC(asOf)
        reply["sessions"] = sessions.map { $0.wire }
        return reply
    }
}

// MARK: - Interval math

struct Interval {
    var start: Date
    var end: Date
}

/// Whole seconds of the union of intervals clipped to each local day; nil if none overlap.
func dailySeconds(_ intervals: [Interval], window: HealthWindow) -> [Date: Int] {
    var values: [Date: Int] = [:]
    for day in window.days {
        let next = window.clock.addDays(1, to: day)
        let clipped = intervals.compactMap { interval -> Interval? in
            let start = max(interval.start, day)
            let end = min(interval.end, next)
            return start < end ? Interval(start: start, end: end) : nil
        }
        if let seconds = unionSeconds(clipped) {
            values[day] = seconds
        }
    }
    return values
}

func unionSeconds(_ intervals: [Interval]) -> Int? {
    let ordered = intervals.sorted { $0.start < $1.start }
    guard var current = ordered.first else { return nil }
    var elapsed: TimeInterval = 0
    for interval in ordered.dropFirst() {
        if interval.start > current.end {
            elapsed += current.end.timeIntervalSince(current.start)
            current = interval
        } else {
            current.end = max(current.end, interval.end)
        }
    }
    elapsed += current.end.timeIntervalSince(current.start)
    return Int(elapsed.rounded(.down))
}

/// Merge asleep samples into session-like intervals across short awakenings.
func groupSleep(_ intervals: [Interval], gap: TimeInterval = Bridge.sleepGap) -> [Interval] {
    var sessions: [Interval] = []
    for interval in intervals.sorted(by: { $0.start < $1.start }) {
        if let last = sessions.last, interval.start <= last.end.addingTimeInterval(gap) {
            sessions[sessions.count - 1].end = max(last.end, interval.end)
        } else {
            sessions.append(interval)
        }
    }
    return sessions
}

// MARK: - Wire values

struct SessionValue {
    let start: Date
    let end: Date
    let exerciseType: Int?

    /// Whole-second bounds so duration_seconds == end - start exactly; nil if empty.
    init?(start: Date, end: Date, exerciseType: Int?) {
        self.start = Bridge.wholeSecond(start)
        self.end = Bridge.wholeSecond(end)
        self.exerciseType = exerciseType
        guard self.end > self.start else { return nil }
    }

    var wire: [String: Any] {
        [
            "start": Bridge.isoUTC(start), "end": Bridge.isoUTC(end),
            "duration_seconds": Int(end.timeIntervalSince(start)),
            "source": Bridge.origin,
            "exercise_type": exerciseType.map { $0 as Any } ?? NSNull(),
        ]
    }
}

enum Reply {
    static func status(_ value: String) -> [String: Any] {
        ["schema_version": 1, "status": value]
    }
}

enum BridgeError: Error {
    case invalidInput
    case unsupported
}

enum Bridge {
    static let origin = "com.apple.health"
    static let sourceMode = "healthkit"
    static let day: TimeInterval = 86_400
    static let maxSleepSpan: TimeInterval = 7 * 86_400
    static let sleepGap: TimeInterval = 30 * 60

    /// Asleep category values; inBed (0) and awake (2) are excluded.
    static let asleepValues: Set<Int> = {
        var values: Set<Int> = [1]  // legacy `asleep`, the same raw value as asleepUnspecified
        if #available(iOS 16.0, *) {
            values.formUnion([
                HKCategoryValueSleepAnalysis.asleepUnspecified.rawValue,
                HKCategoryValueSleepAnalysis.asleepCore.rawValue,
                HKCategoryValueSleepAnalysis.asleepDeep.rawValue,
                HKCategoryValueSleepAnalysis.asleepREM.rawValue,
            ])
        }
        return values
    }()

    private static let isoFormatter: ISO8601DateFormatter = {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        formatter.timeZone = TimeZone(secondsFromGMT: 0)
        return formatter
    }()

    /// RFC 3339 instant in UTC with an explicit "+00:00" offset.
    static func isoUTC(_ date: Date) -> String {
        let text = isoFormatter.string(from: date)
        return text.hasSuffix("Z") ? String(text.dropLast()) + "+00:00" : text
    }

    static func wholeSecond(_ date: Date) -> Date {
        Date(timeIntervalSince1970: date.timeIntervalSince1970.rounded(.down))
    }

    static func isHealthKitError(_ error: Error, _ code: HKError.Code) -> Bool {
        let value = error as NSError
        return value.domain == HKErrorDomain && value.code == code.rawValue
    }
}

// MARK: - Local dates

enum HealthMetric: String, CaseIterable {
    case steps
    case sleep
    case exercise

    var unit: String { self == .steps ? "steps" : "seconds" }

    var readTypes: Set<HKObjectType> {
        var types = Set<HKObjectType>()
        switch self {
        case .steps:
            if let type = HKObjectType.quantityType(forIdentifier: .stepCount) {
                types.insert(type)
            }
        case .sleep:
            if let type = HKObjectType.categoryType(forIdentifier: .sleepAnalysis) {
                types.insert(type)
            }
        case .exercise:
            types.insert(HKObjectType.workoutType())
        }
        return types
    }

    func failure(_ status: String) -> [String: Any] {
        ["status": status, "unit": unit, "days": [Any](), "sessions": [Any]()]
    }
}

/// Gregorian calendar in the device time zone, with today's local midnight.
struct LocalClock {
    let calendar: Calendar
    let today: Date

    init(now: Date = Date()) {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone.current
        self.calendar = calendar
        today = calendar.startOfDay(for: now)
    }

    var zoneID: String { calendar.timeZone.identifier }

    func sameDay(as other: LocalClock) -> Bool {
        zoneID == other.zoneID && today == other.today
    }

    /// First instant of the local day `count` days away (DST-safe via local noon).
    func addDays(_ count: Int, to day: Date) -> Date {
        let noon = calendar.startOfDay(for: day).addingTimeInterval(12 * 3600)
        guard let shifted = calendar.date(byAdding: .day, value: count, to: noon) else { return day }
        return calendar.startOfDay(for: shifted)
    }

    func dayString(_ day: Date) -> String {
        let parts = calendar.dateComponents([.year, .month, .day], from: day)
        return String(format: "%04ld-%02ld-%02ld", parts.year ?? 0, parts.month ?? 0, parts.day ?? 0)
    }

    func parseDay(_ value: Any?) throws -> Date {
        guard let text = value as? String,
              text.range(of: #"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"#, options: .regularExpression) != nil else {
            throw BridgeError.invalidInput
        }
        let parts = text.split(separator: "-").compactMap { Int($0) }
        guard parts.count == 3,
              let noon = calendar.date(from: DateComponents(year: parts[0], month: parts[1], day: parts[2], hour: 12))
        else {
            throw BridgeError.invalidInput
        }
        let day = calendar.startOfDay(for: noon)
        guard dayString(day) == text else { throw BridgeError.invalidInput }
        return day
    }

    /// Mirrors Kotlin conservativeBasicStart: later of (now - 30 x 24 h) and
    /// (today - 30 local days), plus one day; normally today - 29.
    func basicStart(now: Date) -> Date {
        let elapsed = calendar.startOfDay(for: now.addingTimeInterval(-30 * Bridge.day))
        let local = addDays(-30, to: calendar.startOfDay(for: now))
        return addDays(1, to: max(elapsed, local))
    }
}

/// Complete local days [start, end), 1...30 days, end <= today.
struct HealthWindow {
    let clock: LocalClock
    let start: Date
    let end: Date
    let days: [Date]

    init(args: [String: Any], clock: LocalClock) throws {
        let defaultWindow = args["start_date"] == nil && args["end_date"] == nil
        let start = try defaultWindow ? clock.addDays(-7, to: clock.today) : clock.parseDay(args["start_date"])
        let end = try defaultWindow ? clock.today : clock.parseDay(args["end_date"])
        var days: [Date] = []
        var day = start
        while day < end && days.count <= 30 {
            days.append(day)
            day = clock.addDays(1, to: day)
        }
        guard (1...30).contains(days.count), day == end, end <= clock.today else {
            throw BridgeError.invalidInput
        }
        self.clock = clock
        self.start = start
        self.end = end
        self.days = days
    }
}

// MARK: - Request validation (mirrors the Kotlin handler)

enum BridgeMethod: String {
    case metricStatus
    case requestPermissions
    case read
    case accessSnapshot
    case requestHistoryPermission
    case readAggregates
    case readSleepSessions
}

struct BridgeRequest {
    let method: BridgeMethod
    var metrics: [HealthMetric] = HealthMetric.allCases
    var window: HealthWindow?
    var authorizedStart: Date?

    /// nil for an unknown method; throws for invalid arguments.
    init?(method name: String, arguments: Any?) throws {
        guard let method = BridgeMethod(rawValue: name) else { return nil }
        self.method = method
        if method == .accessSnapshot || method == .requestHistoryPermission {
            guard arguments == nil || arguments is NSNull else { throw BridgeError.invalidInput }
            return
        }
        guard let args = arguments as? [String: Any] else { throw BridgeError.invalidInput }
        let rawSleep = method == .readSleepSessions
        let aggregatesOnly = method == .readAggregates
        let isRead = method == .read || aggregatesOnly || rawSleep
        if !rawSleep {
            guard let names = args["metrics"] as? [Any], !names.isEmpty,
                  names.count <= HealthMetric.allCases.count else {
                throw BridgeError.invalidInput
            }
            let parsed = try names.map { name -> HealthMetric in
                guard let key = name as? String, let metric = HealthMetric(rawValue: key) else {
                    throw BridgeError.invalidInput
                }
                return metric
            }
            guard Set(parsed).count == parsed.count else { throw BridgeError.invalidInput }
            metrics = parsed
        }
        let allowed: Set<String>
        switch method {
        case .readSleepSessions:
            allowed = ["start_date", "end_date", "source_mode", "authorized_start"]
        case .readAggregates:
            allowed = ["metrics", "start_date", "end_date", "toolbox_only", "source_mode"]
        case .read:
            allowed = ["metrics", "start_date", "end_date", "source_mode"]
        default:
            allowed = ["metrics"]
        }
        let keys = Set(args.keys)
        guard keys.isSubset(of: allowed) else { throw BridgeError.invalidInput }
        guard isRead else { return }

        let clock = LocalClock()
        let window = try HealthWindow(args: args, clock: clock)
        var scoped = false
        if let mode = args["source_mode"] {
            guard args["toolbox_only"] == nil, (mode as? String) == Bridge.sourceMode else {
                throw BridgeError.invalidInput
            }
            scoped = true
        } else if aggregatesOnly {
            // Accepted for parity with Android; HealthKit has one merged origin.
            guard let toolboxOnly = args["toolbox_only"] as? Bool else { throw BridgeError.invalidInput }
            scoped = toolboxOnly
        }
        if rawSleep {
            guard keys == allowed, scoped else { throw BridgeError.invalidInput }
            if let raw = args["authorized_start"], !(raw is NSNull) {
                let floor = try clock.parseDay(raw)
                guard floor <= clock.today else { throw BridgeError.invalidInput }
                authorizedStart = floor
            }
        }
        if aggregatesOnly {
            guard args["start_date"] != nil, args["end_date"] != nil else { throw BridgeError.invalidInput }
        }
        guard (!aggregatesOnly && !scoped) || window.start >= clock.addDays(-90, to: clock.today) else {
            throw BridgeError.invalidInput
        }
        self.window = window
    }
}
