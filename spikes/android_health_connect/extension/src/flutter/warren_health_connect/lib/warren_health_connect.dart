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
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      return {'status': 'unavailable'};
    }
    try {
      return await _channel.invokeMapMethod<String, dynamic>(method);
    } on PlatformException {
      return {'status': 'error'};
    } on MissingPluginException {
      return {'status': 'error'};
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invoke);
    super.dispose();
  }
}
