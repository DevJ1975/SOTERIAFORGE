package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import kotlinx.serialization.Serializable

// Training programs (course folders, PR 132): Forklift Operator, Forge Manufacturing,
// Hazard Communication... A folder only groups courses; progress still comes from
// enrollments, so the app joins the two itself, the way the web Courses page does
// (apps/learner/src/app/pages/folders/course-folders.ts). Mirrors ForgeLearn/Folders.swift.

/** `GET course-folders`: one training program and its courses in teaching order. */
@Serializable
data class CourseFolder(
    val id: String,
    val slug: String = "",
    val title: String,
    val summary: String = "",
    /** "Before you start": one point per line. */
    val intro: String = "",
    /** The preview: an `asset:<uuid>` video (or a still picture), "" without one. */
    val trailerRef: String = "",
    /** "video", "image", or "" when there's no preview. */
    val trailerKind: String = "",
    val posterRef: String = "",
    val courses: List<Entry> = emptyList(),
) {
    @Serializable
    data class Entry(
        val courseId: String,
        /** Why this course is here or what to do first, from the author. */
        val note: String = "",
        /** The course's lessons added up; null when no lesson has an estimate. */
        val minutes: Int? = null,
    )

    /** The intro as separate points (the web shows each line as a bullet). */
    val introPoints: List<String> get() = intro.lines().map { it.trim() }.filter { it.isNotEmpty() }

    /** Minutes for the whole program, only when every course has an estimate. */
    val totalMinutes: Int?
        get() {
            val all = courses.mapNotNull { it.minutes }
            return if (all.size == courses.size && all.isNotEmpty()) all.sum() else null
        }
}

/** `GET courses`: a course the learner can open, started or not. */
@Serializable
data class CatalogCourse(val id: String, val title: String, val summary: String? = null)

@Serializable private class NoBody

suspend fun LearnApi.courseFolders(): List<CourseFolder> = client.send(Endpoint.get("course-folders"))

suspend fun LearnApi.catalog(): List<CatalogCourse> = client.send(Endpoint.get("courses"))

/** Start a published course. Safe to repeat: the server never resets progress. */
suspend fun LearnApi.enroll(courseId: String) = client.sendIgnoringBody(Endpoint.post("courses/$courseId/enroll", NoBody()))
