package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import kotlinx.serialization.Serializable

// Support tickets (backend/apps/support, the web's /support pages). A learner opens a
// ticket, the company's admins (or Forge staff) answer, and the conversation lives on
// the ticket. Numbers carry the company prefix ("GPD-0042"), so they are what we route
// on. Mirrors ForgeLearn/Support.swift.
//
// The server stores the request's User-Agent as the ticket's "device". OkHttp's own
// ("okhttp/5.x") says nothing useful, so the app passes a [device] line naming the app
// version, Android version and phone model.

/** One ticket as the person who opened it sees it. */
@Serializable
data class SupportTicket(
    val id: String,
    val number: String,
    val subject: String,
    val category: String,
    val categoryLabel: String,
    val priority: String,
    /** open, in_progress, waiting, resolved or closed. */
    val status: String,
    val statusLabel: String,
    val createdAt: String,
    val lastActivityAt: String,
    val resolvedAt: String? = null,
    /** Support replied since the learner last opened it. */
    val unread: Boolean = false,
    val messageCount: Int? = null,
) {
    /** Resolved and closed tickets don't owe anybody anything; they sort below the rest. */
    val isDone: Boolean get() = status == "resolved" || status == "closed"

    /** "Waiting on you": support asked the learner something. */
    val needsMe: Boolean get() = status == "waiting"
}

@Serializable
data class SupportMessage(
    val id: String,
    val authorName: String,
    /** Written by support rather than the learner: drawn on the other side. */
    val staff: Boolean,
    val body: String,
    /** Set when this message moved the ticket (a bare status change has an empty body). */
    val statusChange: String? = null,
    val statusChangeLabel: String? = null,
    val createdAt: String,
)

@Serializable
data class SupportThread(val ticket: SupportTicket, val messages: List<SupportMessage>)

/** `GET support/options`: choices for a new ticket and a problem report, with labels. */
@Serializable
data class SupportOptions(
    val categories: List<Choice> = emptyList(),
    val priorities: List<Choice> = emptyList(),
    val reasons: List<Choice> = emptyList(),
) {
    @Serializable
    data class Choice(val value: String, val label: String)
}

/**
 * Where the learner was when they reported a problem. The server keeps only these keys
 * (backend/apps/support/problems.py) and leaves out nulls.
 */
@Serializable
data class ProblemContext(
    val app: String = "android",
    val courseId: String? = null,
    val lessonId: String? = null,
    val pageTitle: String? = null,
    val slide: Int? = null,
    val slideCount: Int? = null,
    val appVersion: String? = null,
    val screen: String? = null,
    val lang: String? = null,
)

/**
 * The six reasons on the Report a problem sheet, in the server's order
 * (`ProblemReason` in backend/apps/support/models.py). Picture buttons, not a form:
 * many learners read little, so the reason has to be something they can point at.
 */
enum class ProblemReason(val apiValue: String) {
    WrongAnswer("wrong_answer"),
    Words("words"),
    Media("media"),
    Stuck("stuck"),
    Broken("broken"),
    Other("other"),
}

@Serializable
private data class TicketList(val tickets: List<SupportTicket>)

@Serializable
private data class NewTicket(val subject: String, val body: String, val category: String, val priority: String)

@Serializable
private data class Reply(val body: String, val status: String? = null)

@Serializable
private data class ReplyResult(val ticket: SupportTicket)

@Serializable
private data class ProblemBody(val reason: String, val note: String, val blocking: Boolean, val context: ProblemContext)

private fun Endpoint.withDevice(device: String?) = if (device == null) this else copy(headers = headers + ("User-Agent" to device))

suspend fun LearnApi.supportOptions(): SupportOptions = client.send(Endpoint.get("support/options"))

suspend fun LearnApi.myTickets(): List<SupportTicket> = client.send<TicketList>(Endpoint.get("support/tickets")).tickets

/** Opens a ticket. Blank text comes back as the server's field error (an ApiException). */
suspend fun LearnApi.openTicket(subject: String, body: String, category: String, priority: String, device: String? = null): SupportTicket =
    client.send(Endpoint.post("support/tickets", NewTicket(subject, body, category, priority)).withDevice(device))

/** Reading a ticket also marks support's replies as read on the server. */
suspend fun LearnApi.ticket(number: String): SupportThread = client.send(Endpoint.get("support/tickets/$number"))

/**
 * A reply, a status change, or both. Learners may only send "closed" (it's sorted) or
 * "open" (reopen); replying to a waiting or closed ticket reopens it anyway.
 */
suspend fun LearnApi.reply(number: String, body: String, status: String? = null): SupportTicket =
    client.send<ReplyResult>(Endpoint.post("support/tickets/$number/replies", Reply(body, status))).ticket

/**
 * Report a problem from a lesson (`POST support/problems`, the web's flag button). Files
 * a "Problem on a page" ticket that already says where the learner was; the server finds
 * the course version and the latest sim run itself, and emails support at once.
 */
suspend fun LearnApi.reportProblem(reason: ProblemReason, note: String, blocking: Boolean, context: ProblemContext, device: String? = null): SupportTicket =
    client.send(Endpoint.post("support/problems", ProblemBody(reason.apiValue, note.trim(), blocking, context)).withDevice(device))

/** The order the ticket list shows: needs me, then open ones by latest activity, then done ones. */
fun List<SupportTicket>.forList(): List<SupportTicket> = sortedWith(
    compareBy<SupportTicket> { if (it.needsMe) 0 else if (!it.isDone) 1 else 2 }
        .thenByDescending { it.lastActivityAt },
)
