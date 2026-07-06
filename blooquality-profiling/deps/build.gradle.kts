plugins {
    java
    id("com.gradleup.shadow") version "9.2.2"
}

repositories {
    mavenCentral()
}

val depsDir = layout.projectDirectory.dir("jars")
val shaded by configurations.creating
val download by configurations.creating

dependencies {
    // Spark deps just for the build tree to ignore what it can
    compileOnly("org.apache.spark:spark-core_2.13:3.5.7")
    compileOnly("org.apache.spark:spark-sql_2.13:3.5.7")
    // --- normal dependencies to just download ---
    download("org.postgresql:postgresql:42.7.7")

    // --- shaded Cloud SQL connector ---
    shaded("com.google.cloud.sql:postgres-socket-factory:1.27.0")
}

// 🧱Create shaded jar for Cloud SQL connector
tasks.register<com.github.jengelman.gradle.plugins.shadow.tasks.ShadowJar>("shadeCloudSQL") {
    archiveBaseName.set("cloudsql-connector-shaded")
    archiveClassifier.set("")
    archiveVersion.set("")
    destinationDirectory.set(depsDir.asFile)
    configurations = listOf(project.configurations.getByName("shaded"))
    // Shade Guava packages to avoid Spark conflicts
    relocate("com.google.common", "shaded.com.google.common")
    relocate("com.google.guava", "shaded.com.google.guava")

    mergeServiceFiles()
    isZip64 = true
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
}

// Download non shaded jars
tasks.register<Copy>("collectJars") {
    dependsOn(configurations.getByName("download"))
    from({
        configurations.getByName("download").resolvedConfiguration.resolvedArtifacts.map { it.file }
    })
    into(depsDir)
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
}

// Download and shade jars
tasks.register("bundleJars") {
    dependsOn("shadeCloudSQL", "collectJars")
}
