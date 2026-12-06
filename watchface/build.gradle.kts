import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
}

// Release signing credentials are read from keystore.properties in the project
// root (see .gitignore: that file holds secrets and must stay out of version
// control). Reading it at the top level keeps the `java` package name out of
// the android DSL scope, where `java` resolves to the JavaPluginExtension.
val keystorePropsFile = rootProject.file("keystore.properties")
val keystoreProps = Properties().apply {
    if (keystorePropsFile.exists()) {
        keystorePropsFile.inputStream().use { load(it) }
    }
}

android {
    // Watch face format bundles are resource-only (android:hasCode="false").
    // AGP 9 enables Kotlin by default and emits an empty classes.dex, which
    // bundletool rejects: "Watch face with minSdk >= 33 cannot have dex
    // files". Same switch as in Google's official WFF samples.
    enableKotlin = false

    namespace = "com.watchface.xiaomi5"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.watchface.xiaomi5"
        // Weather data needs WFF v2, available from Wear OS 5 (API 34).
        // Xiaomi Watch 5 ships Wear OS 6, so it is fully covered.
        minSdk = 34
        targetSdk = 37
        versionCode = 1
        versionName = "1.0.0"
    }

    signingConfigs {
        create("release") {
            storeFile = rootProject.file(keystoreProps.getProperty("storeFile", "watchface-release.jks"))
            storePassword = keystoreProps.getProperty("storePassword", "")
            keyAlias = keystoreProps.getProperty("keyAlias", "watchface-release")
            keyPassword = keystoreProps.getProperty("keyPassword", "")
        }
    }

    buildTypes {
        release {
            // Watch Face Format bundles are resource-only (android:hasCode="false"),
            // so there is no code to shrink. Keep resources: the renderer loads them
            // by name at runtime and R8 would not see those references.
            // minifyEnabled is needed to strip the empty classes.dex that AGP 9
            // still emits even with enableKotlin=false, causing bundletool to
            // reject the AAB ("Watch face with minSdk >= 33 cannot have dex files").
            isMinifyEnabled = true
            isShrinkResources = false
            signingConfig = signingConfigs.getByName("release")
        }
    }
}
