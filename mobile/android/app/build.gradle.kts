plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
    // Firebase settings from app/google-services.json (git-ignored; Firebase console > Project settings > Your apps).
    // Applied below, only for the live app.
    id("com.google.gms.google-services") apply false
}

// The sample-data build (`flutter build apk -t lib/main_demo.dart`) is its own app, com.gaitsafe.app.sample,
// "GaitSafe Sample", so it installs next to the live app instead of replacing it (owner, 18 Dec 2026). It needs no
// push, so it gets no Firebase settings and needs no second app registered in Firebase.
val sampleBuild = (project.findProperty("target") as String?)?.replace('\\', '/')?.endsWith("lib/main_demo.dart") == true
if (!sampleBuild) {
    apply(plugin = "com.google.gms.google-services")
}

android {
    namespace = "com.gaitsafe.app"
    // 37: flutter_reactive_ble 5.6.0 and permission_handler_android 14.1 compile against it (camera binding);
    // AGP 9.0.1 only recommends up to 36 and warns, the build works
    compileSdk = 37
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // Registered in Firebase (Cloud Messaging); google-services.json must have this package name
        applicationId = "com.gaitsafe.app"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
        if (sampleBuild) applicationIdSuffix = ".sample"
        manifestPlaceholders["appLabel"] = if (sampleBuild) "GaitSafe Sample" else "GaitSafe AI"
    }

    buildTypes {
        release {
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
