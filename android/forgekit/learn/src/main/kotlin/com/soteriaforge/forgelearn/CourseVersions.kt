package com.soteriaforge.forgelearn

import kotlinx.serialization.Serializable

// Course versions and "What's new" (PR 136, docs/course-versioning.md). A course loaded
// from content files carries a version ("1.2.0") and a changelog, newest release first.
// The course page shows the newest notes, or, for someone who finished an older version,
// everything that changed since. Same rules as libs/ui sf-course-changelog.component.ts,
// so the web, iPad and Android pages always agree on what a learner sees.

/** One release in a course's changelog (backend/apps/learning/versioning.py). */
@Serializable
data class CourseRelease(
    val version: String,
    /** The release day, YYYY-MM-DD. */
    val date: String = "",
    /** Which number went up: major, minor or patch. */
    val kind: String = "patch",
    val changes: List<Change> = emptyList(),
) {
    @Serializable
    data class Change(
        /** Added, Changed, Fixed or Removed (the CHANGELOG.md headings). */
        val section: String,
        val items: List<String> = emptyList(),
    )
}

object CourseVersions {
    /** (major, minor, patch), or null for a blank or oddly written version. */
    fun parse(version: String): Triple<Int, Int, Int>? {
        val match = Regex("""^(\d+)\.(\d+)\.(\d+)$""").find(version.trim()) ?: return null
        val (major, minor, patch) = match.destructured
        return Triple(major.toInt(), minor.toInt(), patch.toInt())
    }

    /**
     * Whether version [a] is older than [b]. A version we can't read is never "older":
     * better to show the newest notes than to tell someone they're out of date by mistake.
     */
    fun isOlder(a: String, b: String): Boolean {
        val x = parse(a) ?: return false
        val y = parse(b) ?: return false
        return compareValuesBy(x, y, { it.first }, { it.second }, { it.third }) < 0
    }

    /**
     * The releases a learner should read: everything newer than the version they
     * finished, or just the newest one when they haven't finished (or finished this one).
     */
    fun releasesToShow(changelog: List<CourseRelease>, completedVersion: String = ""): List<CourseRelease> {
        val newest = changelog.firstOrNull() ?: return emptyList()
        if (completedVersion.isNotEmpty() && isOlder(completedVersion, newest.version)) {
            return changelog.filter { isOlder(completedVersion, it.version) }
        }
        return listOf(newest)
    }

    /** 0.x is a draft: the trainer hasn't signed the content off yet. */
    fun isDraft(version: String): Boolean = parse(version)?.first == 0

    /**
     * The version the learner finished, when it's older than the course now (the page
     * then says "You finished version X. Here's what changed"); otherwise null.
     */
    fun finishedOlder(version: String, completedVersion: String): String? =
        completedVersion.takeIf { it.isNotEmpty() && isOlder(it, version) }
}
