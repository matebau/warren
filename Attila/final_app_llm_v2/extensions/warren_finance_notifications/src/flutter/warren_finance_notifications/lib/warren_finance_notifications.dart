import 'package:flet/flet.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    if (control.type == 'WarrenFinanceNotifications') {
      return FinanceNotificationService(control: control);
    }
    return null;
  }
}

class FinanceNotificationService extends FletService {
  static const _channel = MethodChannel('com.warren.financenotifications/fixture');
  static const _methods = {
    'status', 'enableSynthetic', 'openNotificationAccessSettings',
    'clearAndDisconnect', 'readObservations', 'realStatus',
    'startPilot', 'stopPilot', 'clearPilot', 'readRealObservations',
  };

  FinanceNotificationService({required super.control});

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invoke);
  }

  Future<dynamic> _invoke(String method, dynamic args) async {
    if (!_methods.contains(method)) {
      return {'schema_version': 1, 'status': 'invalid_input'};
    }
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      return {'schema_version': 1, 'status': 'unavailable'};
    }
    try {
      return await _channel.invokeMapMethod<String, dynamic>(method, args);
    } on PlatformException {
      return {'schema_version': 1, 'status': 'error'};
    } on MissingPluginException {
      return {'schema_version': 1, 'status': 'unavailable'};
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invoke);
    super.dispose();
  }
}
