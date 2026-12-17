# Release builds shrink the code. These keep what is reached by reflection or from Rust.

# JNA and the UniFFI bindings: Rust calls back into these by name.
-keep class com.sun.jna.** { *; }
-keep class * implements com.sun.jna.** { *; }
-keep class com.soteriaforge.forgecore.ffi.** { *; }
-dontwarn java.awt.**

# kotlinx.serialization: keep the generated serializers of our models.
-keepclassmembers class com.soteriaforge.** {
    *** Companion;
}
-keepclasseswithmembers class com.soteriaforge.** {
    kotlinx.serialization.KSerializer serializer(...);
}
