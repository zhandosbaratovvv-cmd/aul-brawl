pluginManagement {
    repositories { google(); maven("https://repo1.maven.org/maven2"); gradlePluginPortal() }
}
rootProject.name = "Dawnblade"
include("core", "android", "lwjgl3")
