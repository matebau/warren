import EventKit
import Flutter
import UIKit

public class WarrenDeviceCalendarPlugin: NSObject, FlutterPlugin {
    private static let maxEvents = 500
    private static let dayMs: Int64 = 24 * 60 * 60 * 1000

    private let store = EKEventStore()
    private var permissionRequestInFlight = false

    public static func register(with registrar: FlutterPluginRegistrar) {
        let channel = FlutterMethodChannel(
            name: "com.warren.devicecalendar/events",
            binaryMessenger: registrar.messenger()
        )
        let instance = WarrenDeviceCalendarPlugin()
        registrar.addMethodCallDelegate(instance, channel: channel)
    }

    public func handle(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
        switch call.method {
        case "permissionStatus":
            result(["status": hasAccess() ? "granted" : "denied"])
        case "requestPermission":
            requestPermission(result)
        case "readEvents":
            readEvents(call, result)
        default:
            result(["status": "invalid_method"])
        }
    }

    // MARK: - Permission

    private func hasAccess() -> Bool {
        let status = EKEventStore.authorizationStatus(for: .event)
        if #available(iOS 17.0, *) {
            return status == .fullAccess
        }
        return status == .authorized
    }

    private func requestPermission(_ result: @escaping FlutterResult) {
        if hasAccess() {
            result(["status": "granted"])
            return
        }
        let current = EKEventStore.authorizationStatus(for: .event)
        // Once the user decided (or the device restricts it) iOS never prompts again.
        if current != .notDetermined {
            result(["status": "denied"])
            return
        }
        if permissionRequestInFlight {
            result(["status": "busy"])
            return
        }
        permissionRequestInFlight = true
        let completion: (Bool, Error?) -> Void = { [weak self] granted, error in
            DispatchQueue.main.async {
                self?.permissionRequestInFlight = false
                if let error = error {
                    result(["status": "error", "message": error.localizedDescription])
                } else {
                    result(["status": granted ? "granted" : "denied"])
                }
            }
        }
        if #available(iOS 17.0, *) {
            store.requestFullAccessToEvents(completion: completion)
        } else {
            store.requestAccess(to: .event, completion: completion)
        }
    }

    // MARK: - Events

    private func readEvents(_ call: FlutterMethodCall, _ result: @escaping FlutterResult) {
        guard hasAccess() else {
            result(["status": "denied", "events": [[String: Any]]()])
            return
        }
        let args = call.arguments as? [String: Any] ?? [:]
        let nowMs = Int64(Date().timeIntervalSince1970 * 1000)
        let startMs = (args["start_ms"] as? NSNumber)?.int64Value ?? (nowMs - 14 * Self.dayMs)
        let endMs = (args["end_ms"] as? NSNumber)?.int64Value ?? (nowMs + 45 * Self.dayMs)
        let email = ((args["account_email"] as? String) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)

        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            guard let self = self else { return }
            let payload = self.queryEvents(startMs: startMs, endMs: endMs, email: email)
            DispatchQueue.main.async { result(payload) }
        }
    }

    private func matchesEmail(_ filter: String, _ account: String) -> Bool {
        return filter.isEmpty || account.caseInsensitiveCompare(filter) == .orderedSame
    }

    private func queryEvents(startMs: Int64, endMs: Int64, email: String) -> [String: Any] {
        var calendarNames: [String] = []
        for cal in store.calendars(for: .event) {
            let account = cal.source?.title.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            if !matchesEmail(email, account) { continue }
            let title = cal.title.trimmingCharacters(in: .whitespacesAndNewlines)
            let label = !title.isEmpty ? title : account
            if !label.isEmpty && !calendarNames.contains(label) {
                calendarNames.append(label)
            }
        }

        let start = Date(timeIntervalSince1970: Double(startMs) / 1000.0)
        let end = Date(timeIntervalSince1970: Double(endMs) / 1000.0)
        let predicate = store.predicateForEvents(withStart: start, end: end, calendars: nil)
        let found = store.events(matching: predicate).sorted { $0.startDate < $1.startDate }

        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = TimeZone(secondsFromGMT: 0)!
        let local = Calendar.current

        var events: [[String: Any]] = []
        for ev in found {
            if events.count >= Self.maxEvents { break }
            if ev.status == .canceled { continue }
            guard let startDate = ev.startDate else { continue }
            let account = ev.calendar?.source?.title.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            if !matchesEmail(email, account) { continue }

            let title = (ev.title ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            let location = (ev.location ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            let calName = (ev.calendar?.title ?? "").trimmingCharacters(in: .whitespacesAndNewlines)

            var beginMs = Int64((startDate.timeIntervalSince1970 * 1000).rounded())
            var finishMs: Int64
            if ev.isAllDay {
                // Emit UTC-midnight boundaries of the local calendar dates, end exclusive,
                // matching Android's all-day representation.
                let sc = local.dateComponents([.year, .month, .day], from: startDate)
                let startDay = utc.date(from: sc) ?? startDate
                beginMs = Int64((startDay.timeIntervalSince1970 * 1000).rounded())
                var endDay = startDay
                if let endDate = ev.endDate, endDate > startDate {
                    let ec = local.dateComponents([.year, .month, .day, .hour, .minute, .second], from: endDate)
                    let isMidnight = (ec.hour ?? 0) == 0 && (ec.minute ?? 0) == 0 && (ec.second ?? 0) == 0
                    var dayOnly = DateComponents()
                    dayOnly.year = ec.year
                    dayOnly.month = ec.month
                    dayOnly.day = ec.day
                    endDay = utc.date(from: dayOnly) ?? startDay
                    if !isMidnight {
                        // Typical EventKit all-day end is 23:59:59 on the last day: make it exclusive.
                        endDay = utc.date(byAdding: .day, value: 1, to: endDay) ?? endDay
                    }
                }
                finishMs = Int64((endDay.timeIntervalSince1970 * 1000).rounded())
                if finishMs <= beginMs { finishMs = beginMs + Self.dayMs }
            } else {
                if let endDate = ev.endDate {
                    finishMs = Int64((endDate.timeIntervalSince1970 * 1000).rounded())
                } else {
                    finishMs = 0
                }
                if finishMs <= beginMs { finishMs = beginMs + 3_600_000 }
            }

            let eventId = ev.eventIdentifier ?? UUID().uuidString
            events.append([
                "id": "ios:\(eventId):\(beginMs)",
                "title": title.isEmpty ? "Untitled event" : title,
                "start_ms": beginMs,
                "end_ms": finishMs,
                "is_all_day": ev.isAllDay,
                "location": location,
                "calendar_name": calName,
                "account_name": account,
            ])
        }

        return [
            "status": "ok",
            "timezone": TimeZone.current.identifier,
            "filtered_email": email,
            "calendars": calendarNames,
            "events": events,
        ]
    }
}
