#
# Read-only EventKit bridge for Warren (iOS).
#
Pod::Spec.new do |s|
  s.name             = 'warren_device_calendar'
  s.version          = '0.1.0'
  s.summary          = 'Minimalistic read-only EventKit bridge for Warren.'
  s.description      = 'Reads the iOS device calendar over a Flutter method channel.'
  s.homepage         = 'https://github.com/matebau/warren'
  s.license          = { :type => 'Proprietary' }
  s.author           = { 'Warren' => 'noreply@example.com' }
  s.source           = { :path => '.' }
  s.source_files     = 'Classes/**/*'
  s.dependency 'Flutter'
  s.platform         = :ios, '15.0'
  s.frameworks       = 'EventKit'

  # Flutter.framework does not contain an i386 slice.
  s.pod_target_xcconfig = { 'DEFINES_MODULE' => 'YES', 'EXCLUDED_ARCHS[sdk=iphonesimulator*]' => 'i386' }
  s.swift_version    = '5.0'
end
