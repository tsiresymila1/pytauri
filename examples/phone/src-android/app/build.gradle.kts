import java.util.Properties
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// written by `pytauri-next android` from app.toml, at each build
val app = Properties().apply {
    rootProject.file(".pytauri/app.properties").inputStream().use { load(it) }
}

android {
    compileSdk = 37
    namespace = "pytauri.host" // the package that the native library knows
    defaultConfig {
        manifestPlaceholders["usesCleartextTraffic"] = "false"
        applicationId = app.getProperty("applicationId")
        manifestPlaceholders["appName"] = app.getProperty("name")
        minSdk = 24
        targetSdk = 37
        versionCode = app.getProperty("versionCode").toInt()
        versionName = app.getProperty("versionName")
    }

    signingConfigs {
        create("release") {
            val props = Properties()
            rootProject.file(".pytauri/keystore.properties").takeIf { it.exists() }?.inputStream()?.use { props.load(it) }
            props.getProperty("storeFile")?.let { storeFile = file(it) }
            storePassword = props.getProperty("password")
            keyAlias = props.getProperty("keyAlias")
            keyPassword = props.getProperty("keyPassword")
        }
    }
    buildTypes {
        getByName("debug") {
            manifestPlaceholders["usesCleartextTraffic"] = "true"
            isDebuggable = true
            isJniDebuggable = true
            isMinifyEnabled = false
        }
        getByName("release") {
            signingConfig = signingConfigs.getByName("release")
            optimization {
               enable = true
            }
            proguardFiles(
                "proguard-rules.pro",
                rootProject.file(".pytauri/proguard.pro")
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_1_8
        targetCompatibility = JavaVersion.VERSION_1_8
    }
    buildFeatures {
        buildConfig = true
    }
    // an archive with the name of a library: there is nothing to strip
    packaging.jniLibs.keepDebugSymbols.add("**/libpyroot.so")
}

kotlin {
    compilerOptions {
        jvmTarget = JvmTarget.JVM_1_8
    }
}

dependencies {
    implementation("androidx.webkit:webkit:1.14.0")
    implementation("androidx.appcompat:appcompat:1.7.1")
    implementation("androidx.activity:activity-ktx:1.10.1")
    implementation("com.google.android.material:material:1.12.0")
    implementation("androidx.lifecycle:lifecycle-process:2.10.0")
}

// generated: the activity of Tauri, and the Kotlin plugins of the app with their dependencies
android.sourceSets.getByName("main").java.srcDirs(
    rootProject.file(".pytauri/java"),
    rootProject.file(".pytauri/plugins"),
)
// the permissions and services of the plugins, merged with src/main/AndroidManifest.xml
for (type in listOf("debug", "release")) {
    android.sourceSets.getByName(type).manifest.srcFile(rootProject.file(".pytauri/AndroidManifest.xml"))
}
// the permissions and services of the plugins, merged with src/main/AndroidManifest.xml
for (type in listOf("debug", "release")) {
    android.sourceSets.getByName(type).manifest.srcFile(rootProject.file(".pytauri/AndroidManifest.xml"))
}
// an APK to share: 40% smaller, its libraries are unpacked by the installation. Google Play
// compresses what it sends by itself
android.packaging.jniLibs.useLegacyPackaging = project.hasProperty("pytauri.compress")
apply(from = rootProject.file(".pytauri/app.gradle.kts"))
