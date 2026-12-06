#
# Read-only Apple HealthKit bridge for the Warren Flet app (iOS side of
# warren_health_connect). Same method channel and reply contract as Android.
#
Pod::Spec.new do |s|
  s.name             = 'warren_health_connect'
  s.version          = '0.1.0'
  s.summary          = 'Read-only HealthKit steps, sleep and exercise bridge for Warren.'
  s.description      = <<-DESC
Reads daily steps, sleep and exercise from Apple Health over the
com.warren.healthconnect/steps method channel used by the Android build.
                       DESC
  s.homepage         = 'http://example.com'
  s.license          = { :type => 'Proprietary', :text => 'Internal Warren plugin.' }
  s.author           = { 'Warren' => 'email@example.com' }
  s.source           = { :path => '.' }
  # One copy of the Swift source, shared with the Swift Package Manager layout.
  s.source_files     = 'warren_health_connect/Sources/warren_health_connect/**/*.swift'
  s.dependency 'Flutter'
  s.platform         = :ios, '15.0'
  s.frameworks       = 'HealthKit'

  # Flutter.framework does not contain a i386 slice.
  s.pod_target_xcconfig = { 'DEFINES_MODULE' => 'YES', 'EXCLUDED_ARCHS[sdk=iphonesimulator*]' => 'i386' }
  s.swift_version    = '5.0'
end
