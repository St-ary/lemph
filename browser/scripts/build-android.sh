#!/usr/bin/env bash
# Build the Lemph Browser Android APK (signed with the standard debug key for sideloading).
set -euo pipefail
cd "$(dirname "$0")/../android"
export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk-amd64}"
export ANDROID_HOME="${ANDROID_HOME:-/opt/android-sdk}"
export ANDROID_SDK_ROOT="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
./gradlew --no-daemon assembleRelease
cp app/build/outputs/apk/release/app-release.apk ../dist/lemph-browser-android-1.4.1.apk
echo "Built dist/lemph-browser-android-1.4.1.apk"
