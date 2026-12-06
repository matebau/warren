import 'package:flet/flet.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    if (control.type == 'WarrenDeviceCalendar') {
      return DeviceCalendarService(control: control);
    }
    return null;
  }
}

class DeviceCalendarService extends FletService {
  static const _channel = MethodChannel('com.warren.devicecalendar/events');

  DeviceCalendarService({required super.control});

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invoke);
  }

  Future<dynamic> _invoke(String method, dynamic args) async {
    if (!const {'permissionStatus', 'requestPermission', 'readEvents'}.contains(method)) {
      return {'status': 'invalid_method'};
    }
    if (kIsWeb ||
        (defaultTargetPlatform != TargetPlatform.android &&
            defaultTargetPlatform != TargetPlatform.iOS)) {
      return {'status': 'unavailable'};
    }
    try {
      return await _channel.invokeMapMethod<String, dynamic>(method, args);
    } on PlatformException catch (e) {
      return {'status': 'error', 'message': e.message ?? 'Platform error'};
    } on MissingPluginException {
      return {'status': 'unavailable'};
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invoke);
    super.dispose();
  }
}
