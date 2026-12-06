import 'package:flet/flet.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    if (control.type == 'WarrenHealthConnect') {
      return HealthConnectService(control: control);
    }
    return null;
  }
}

class HealthConnectService extends FletService {
  static const _channel = MethodChannel('com.warren.healthconnect/steps');

  HealthConnectService({required super.control});

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invoke);
  }

  Future<dynamic> _invoke(String method, dynamic args) async {
    if (!const {
      'metricStatus', 'requestPermissions', 'read', 'accessSnapshot',
      'requestHistoryPermission', 'readAggregates', 'readSleepSessions',
    }.contains(method)) {
      return {'schema_version': 1, 'status': 'invalid_input'};
    }
    // Android answers from Health Connect, iOS from HealthKit, on one channel.
    if (kIsWeb ||
        (defaultTargetPlatform != TargetPlatform.android &&
            defaultTargetPlatform != TargetPlatform.iOS)) {
      return {'schema_version': 1, 'status': 'unavailable'};
    }
    try {
      return await _channel.invokeMapMethod<String, dynamic>(method, args);
    } on PlatformException {
      return {'schema_version': 1, 'status': 'error'};
    } on MissingPluginException {
      return {'schema_version': 1, 'status': 'error'};
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invoke);
    super.dispose();
  }
}
