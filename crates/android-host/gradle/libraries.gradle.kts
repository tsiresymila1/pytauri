
// Added to the `build.gradle.kts` of the project template by `scripts/android/build_host.py`:
// `publish` writes each library, compiled, in a Maven repository made of files (`-Prepo`).
subprojects {
    afterEvaluate {
        // the Tauri plugins name older ones than their dependencies need
        extensions.getByType(com.android.build.gradle.LibraryExtension::class.java).compileSdkVersion(37)
        val version = property("libraryVersion").toString()
        val dependencies = listOf("api", "implementation").flatMap { configurations.getByName(it).dependencies }
        val publish = tasks.register("publish")
        for (variant in listOf("debug", "release")) {
            val directory = file("${property("repo")}/pytauri/$variant/$name/$version")
            val base = "$name-$version"
            val xml = dependencies.joinToString("") {
                val (group, wanted) =
                    if (it is ProjectDependency) "pytauri.$variant" to version else it.group to it.version
                "<dependency><groupId>${checkNotNull(group)}</groupId><artifactId>${it.name}</artifactId>" +
                    "<version>${checkNotNull(wanted)}</version><scope>runtime</scope></dependency>"
            }
            val pom =
                "<project xmlns=\"http://maven.apache.org/POM/4.0.0\"><modelVersion>4.0.0</modelVersion>" +
                    "<groupId>pytauri.$variant</groupId><artifactId>$name</artifactId><version>$version</version>" +
                    "<packaging>aar</packaging><dependencies>$xml</dependencies></project>\n"
            val copy = tasks.register<Copy>("publish-$variant") {
                dependsOn("assemble${variant.replaceFirstChar { it.uppercase() }}")
                from(layout.buildDirectory.file("outputs/aar/${project.name}-$variant.aar"))
                rename { "$base.aar" }
                into(directory)
                doLast { directory.resolve("$base.pom").writeText(pom) }
            }
            publish.configure { dependsOn(copy) }
        }
    }
}
