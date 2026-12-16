# Support tickets: how-to wiki

Learners ask for help with **support tickets** from the **Support** page of the learner
portal. Every ticket number starts with the organization's 6-digit Tenant ID, then the
ticket's own counter: `482917-000012`. Tickets, messages and status are stored in the
database (`backend/apps/support`), under row-level security like every tenant table.

The same guide, with the same pictures, is inside the apps:

| Who                        | Where                                                   | Guide            |
| -------------------------- | ------------------------------------------------------- | ---------------- |
| Learners                   | Learner portal, **Support** in the menu (`/support`)    | `/support/guide` |
| Training admins            | Admin app, **Support tickets** card (`/support`)        | `/support/guide` |
| Soteria Forge support desk | Platform console, **Support tickets** card (`/support`) | `/support/guide` |

The public website no longer has a support form or a Support link in its top menu. Its
`/support` page is now **Help and FAQ** (footer link), and points learners to the portal.

## Setup on the server

| Setting (`deploy/vps/.env`)          | What it does                                                                           |
| ------------------------------------ | -------------------------------------------------------------------------------------- |
| `FORGE_SUPPORT_NOTIFY_EMAIL`         | Who is emailed about every new ticket and every learner reply. Comma-separated.        |
| `FORGE_SUPPORT_NOTIFY_TENANT_ADMINS` | `true` also emails each organization's own admins about their tickets. Off by default. |

Emails go through the server's normal outgoing email. If that isn't set up yet, nothing
is lost: tickets and replies still work, and the inbox shows them. Learners who sign in
with a username and PIN have no email, so they only see replies on their Support page.

## Rules the system follows

- A ticket starts **Open**. A staff reply moves it to **Waiting on you** unless staff
  pick another status. A learner reply reopens a waiting, resolved or closed ticket.
- Learners can close their own ticket; only staff set Working on it, Waiting, Resolved.
- Training admins see and answer only their organization's tickets. Instructors don't
  see tickets. Superadmins see every organization's.
- Every new ticket and every status change is in the audit log.
- Tickets can't be deleted; close them.

## Re-taking the screenshots

The pictures are in `libs/tenant/src/assets/support-guide/` (1400 px wide desktop,
700 px wide folded iPhone Duo). They were taken from the real apps running locally
(`seed_demo`, learner on 4200, admin on 4201, superadmin on 4202) with Playwright. Keep
the file names: the guide text in `libs/tenant/src/lib/support-guide-content.ts` refers
to them, and this page is generated from that file.

## How to get help with a support ticket

_For learners_

A support ticket is a message to the people who help you with Soteria Forge. Every ticket gets its own number, and every reply stays in one place, so nothing gets lost. This guide shows each step with a picture.

### 1. Open Support

Tap or click Support in the menu. On a computer the menu is on the left. On a phone, including a folded iPhone Duo, it is the bar at the bottom of the screen.

The Support page lists every ticket you have opened, newest first.

![The Support page with the New ticket button and a list of tickets](../libs/tenant/src/assets/support-guide/learner-1-support-page.png)

### 2. Start a new ticket

Tap New ticket.

Pick the topic that fits best, write a short subject (for example "Simulator stays on loading"), then tell us what happened: what you were doing, what you expected, and what you saw. Error messages help a lot, so copy them in.

If the problem stops you from doing your work or finishing required training, tick "It stops my work". Those tickets go to the top of the list.

Tap Send ticket.

![The new ticket form with topic, subject, details and the It stops my work box](../libs/tenant/src/assets/support-guide/learner-2-new-ticket.png)

### 3. Keep your ticket number

Your ticket opens straight away. The number at the top always starts with your company’s 6-digit Tenant ID, then the ticket’s own number, like 482917-000012.

Use this number whenever you talk to someone about the problem, by phone, email or in person.

![A new ticket showing its number, the Open status and the first message](../libs/tenant/src/assets/support-guide/learner-3-ticket-opened.png)

### 4. Watch for a reply

When support answers, the ticket shows a New reply badge on your Support page. If your account has an email address, you also get an email with a link to the ticket.

No email address (you sign in with a username and PIN)? Check your Support page. Replies always appear there.

![The Support page with a New reply badge on a ticket that is Waiting on you](../libs/tenant/src/assets/support-guide/learner-4-new-reply.png)

### 5. Reply, or close it when it is fixed

Open the ticket to read the reply. Support’s messages are on the right in orange; yours are on the left.

To answer, type in Add a reply and tap Send reply. Replying to a ticket that was Waiting on you, Resolved or Closed opens it again.

If your problem is fixed, tap "My problem is fixed, close it".

![A ticket conversation with the reply box and the close button](../libs/tenant/src/assets/support-guide/learner-5-reply.png)

### 6. It works the same on a folded iPhone Duo

Everything above works on a phone. Folded, the menu is at the bottom and the conversation fills the screen; open, you get more room for the conversation.

![The ticket conversation on a folded iPhone Duo](../libs/tenant/src/assets/support-guide/learner-6-folded.png)

### What each status means

|                    |                                                           |
| ------------------ | --------------------------------------------------------- |
| **Open**           | We have your ticket. Someone will pick it up soon.        |
| **Working on it**  | Someone is looking into it now.                           |
| **Waiting on you** | Support replied and needs an answer or a detail from you. |
| **Resolved**       | Support thinks it is fixed. If it is not, just reply.     |
| **Closed**         | Finished. Replying opens it again.                        |

### Questions

**Who can read my ticket?**

You, your company’s training admins, and the Soteria Forge support team. Other learners cannot.

**I can’t sign in. How do I open a ticket?**

Tickets need you to be signed in. Ask your supervisor or training admin to reset your password or PIN, or email support@soteriaforge.online with your company’s Tenant ID.

**Should I open a new ticket or reply to an old one?**

Same problem: reply to the old ticket so the history stays together. A different problem: open a new ticket.

**Can I reply to the email?**

No. Use the link in the email and reply in the portal, so your answer is saved on the ticket.

## Cómo pedir ayuda con un ticket de soporte (Español)

_Para alumnos_

Un ticket de soporte es un mensaje a las personas que te ayudan con Soteria Forge. Cada ticket tiene su propio número y todas las respuestas quedan en un solo lugar, así no se pierde nada. Esta guía muestra cada paso con una imagen.

### 1. Abre Support

Toca o haz clic en “Support” en el menú. En una computadora el menú está a la izquierda. En un teléfono, incluido el iPhone Duo cerrado, es la barra de la parte de abajo.

La página “Support” muestra todos los tickets que abriste, del más nuevo al más viejo.

![La página Support con el botón New ticket y una lista de tickets](../libs/tenant/src/assets/support-guide/learner-1-support-page.png)

### 2. Abre un ticket nuevo

Toca “New ticket”.

Elige el tema que mejor encaje, escribe un asunto corto (por ejemplo “El simulador se queda cargando”) y cuéntanos qué pasó: qué estabas haciendo, qué esperabas y qué viste. Los mensajes de error ayudan mucho, así que cópialos.

Si el problema no te deja trabajar o terminar una capacitación obligatoria, marca “It stops my work”. Esos tickets van primero en la lista.

Toca “Send ticket”.

![El formulario de ticket nuevo con tema, asunto, detalles y la casilla It stops my work](../libs/tenant/src/assets/support-guide/learner-2-new-ticket.png)

### 3. Guarda tu número de ticket

Tu ticket se abre al momento. El número de arriba siempre empieza con el Tenant ID de 6 dígitos de tu empresa y luego el número del ticket, por ejemplo 482917-000012.

Usa este número siempre que hables con alguien del problema, por teléfono, correo o en persona.

![Un ticket nuevo con su número, el estado Open y el primer mensaje](../libs/tenant/src/assets/support-guide/learner-3-ticket-opened.png)

### 4. Espera la respuesta

Cuando soporte responde, el ticket muestra la etiqueta “New reply” en tu página “Support”. Si tu cuenta tiene correo electrónico, también recibes un correo con un enlace al ticket.

¿No tienes correo (entras con usuario y PIN)? Revisa tu página “Support”. Las respuestas siempre aparecen ahí.

![La página Support con la etiqueta New reply en un ticket Waiting on you](../libs/tenant/src/assets/support-guide/learner-4-new-reply.png)

### 5. Responde, o ciérralo cuando esté resuelto

Abre el ticket para leer la respuesta. Los mensajes de soporte están a la derecha en naranja; los tuyos, a la izquierda.

Para contestar, escribe en “Add a reply” y toca “Send reply”. Si respondes a un ticket “Waiting on you”, “Resolved” o “Closed”, se vuelve a abrir.

Si tu problema ya está resuelto, toca “My problem is fixed, close it”.

![La conversación de un ticket con la caja de respuesta y el botón para cerrarlo](../libs/tenant/src/assets/support-guide/learner-5-reply.png)

### 6. Funciona igual en el iPhone Duo cerrado

Todo lo anterior funciona en el teléfono. Cerrado, el menú está abajo y la conversación ocupa la pantalla; abierto, tienes más espacio para la conversación.

![La conversación de un ticket en un iPhone Duo cerrado](../libs/tenant/src/assets/support-guide/learner-6-folded.png)

### Qué significa cada estado

|                                             |                                                            |
| ------------------------------------------- | ---------------------------------------------------------- |
| **Open (Abierto)**                          | Recibimos tu ticket. Alguien lo tomará pronto.             |
| **Working on it (En proceso)**              | Alguien lo está revisando ahora.                           |
| **Waiting on you (Esperando tu respuesta)** | Soporte respondió y necesita una respuesta o un dato tuyo. |
| **Resolved (Resuelto)**                     | Soporte cree que ya está arreglado. Si no, solo responde.  |
| **Closed (Cerrado)**                        | Terminado. Si respondes, se vuelve a abrir.                |

### Preguntas

**¿Quién puede leer mi ticket?**

Tú, los administradores de capacitación de tu empresa y el equipo de soporte de Soteria Forge. Otros alumnos no.

**No puedo iniciar sesión. ¿Cómo abro un ticket?**

Para abrir un ticket tienes que iniciar sesión. Pide a tu supervisor o administrador de capacitación que restablezca tu contraseña o PIN, o escribe a support@soteriaforge.online con el Tenant ID de tu empresa.

**¿Abro un ticket nuevo o respondo a uno viejo?**

Si es el mismo problema, responde al ticket viejo para que el historial quede junto. Si es otro problema, abre un ticket nuevo.

**¿Puedo responder al correo?**

No. Usa el enlace del correo y responde en el portal, así tu respuesta queda guardada en el ticket.

## How to answer support tickets

_For whoever answers tickets (training admins and Soteria Forge support)_

Learners open tickets from the Support page in their portal. You answer them here. Tenant admins see their own organization’s tickets in the admin app; the Soteria Forge support desk sees every organization’s tickets in the platform console. This guide shows each step with a picture.

### 1. Find the tickets

Admin app: on the dashboard, open Support tickets. Platform console: open Support tickets on the home page.

The list starts on Needs attention: every ticket that is Open, Working on it or Waiting on learner. Tickets marked "Stops work" are on top, then the most recent activity.

A new ticket also arrives by email at the support address set on the server (FORGE_SUPPORT_NOTIFY_EMAIL). The link in that email opens the ticket.

![The support inbox with filters, search and a list of tickets](../libs/tenant/src/assets/support-guide/staff-1-inbox.png)

### 2. Filter and search

Use Show to pick a status (the number in brackets is how many tickets have it) or All.

Search finds a ticket by its number, its subject, or the learner’s name, email or username.

![Show set to All and a search for simulator, with one matching ticket](../libs/tenant/src/assets/support-guide/staff-2-filter.png)

### 3. Open a ticket and read it

The top shows the ticket number (it always starts with the organization’s 6-digit Tenant ID), who sent it, their email or username, the organization, and the browser or app they used.

Learner messages are on the left; support replies are on the right in orange. Status changes appear as small grey lines.

![A ticket opened by support staff with the learner details and conversation](../libs/tenant/src/assets/support-guide/staff-3-ticket.png)

### 4. Reply and set the status

Write your answer in Reply to the learner. Say what to try, or exactly what you need from them.

Under Then set status, choose what happens next. It starts on Waiting on learner, which is right when you asked them something. Pick Resolved when you fixed it, or Working on it when you are still looking.

Tap Send reply. The learner sees it on their Support page and, if they have an email address, gets an email.

![The reply box with the Then set status menu and the Send reply button](../libs/tenant/src/assets/support-guide/staff-4-reply.png)

### 5. Change the status without writing

Leave the reply box empty, choose a status and tap Change status. For example, mark a ticket Working on it so the learner knows someone has it.

Every status change is saved on the ticket and in the audit log, with who did it and when.

![An empty reply box with the Change status button](../libs/tenant/src/assets/support-guide/staff-5-status-only.png)

### Which status to use

|                        |                                                                       |
| ---------------------- | --------------------------------------------------------------------- |
| **Open**               | New, or the learner wrote back. Nobody has picked it up yet.          |
| **Working on it**      | You have it and are looking into it.                                  |
| **Waiting on learner** | You asked the learner something. Their portal shows "Waiting on you". |
| **Resolved**           | You fixed it or answered it. If the learner replies, it opens again.  |
| **Closed**             | Finished for good (the learner can also close their own).             |

### Good to know

**Who answers: the organization’s admin or Soteria Forge?**

Both can. Every ticket emails the Soteria Forge support address. Tenant admins can see and answer their own organization’s tickets in the admin app; switch on FORGE_SUPPORT_NOTIFY_TENANT_ADMINS on the server to email them too.

**The learner has no email address.**

Field workers who sign in with a username and PIN only see replies on their Support page. Tell their supervisor if it is urgent.

**Can I delete a ticket?**

No. Tickets are a record. Close it instead.

**Emails are not arriving.**

Ticket emails use the server’s outgoing email. Until that is set up, tickets still work: check the inbox here.

## Cómo responder tickets de soporte (Español)

_Para quien responde los tickets_

Los alumnos abren tickets desde la página “Support” de su portal. Tú los respondes aquí. Los administradores de cada organización ven los tickets de su organización en la app de administración; el equipo de soporte de Soteria Forge ve los de todas las organizaciones en la consola de la plataforma. Esta guía muestra cada paso con una imagen.

### 1. Encuentra los tickets

App de administración: en el panel, abre “Support tickets”. Consola de la plataforma: abre “Support tickets” en la página de inicio.

La lista empieza en “Needs attention”: todos los tickets “Open”, “Working on it” o “Waiting on learner”. Los marcados “Stops work” van arriba, luego la actividad más reciente.

Cada ticket nuevo también llega por correo a la dirección de soporte configurada en el servidor (FORGE_SUPPORT_NOTIFY_EMAIL). El enlace del correo abre el ticket.

![La bandeja de soporte con filtros, búsqueda y una lista de tickets](../libs/tenant/src/assets/support-guide/staff-1-inbox.png)

### 2. Filtra y busca

Usa “Show” para elegir un estado (el número entre paréntesis es cuántos tickets lo tienen) o “All”.

“Search” encuentra un ticket por su número, su asunto, o el nombre, correo o usuario del alumno.

![Show en All y una búsqueda de simulator, con un ticket encontrado](../libs/tenant/src/assets/support-guide/staff-2-filter.png)

### 3. Abre un ticket y léelo

Arriba ves el número del ticket (siempre empieza con el Tenant ID de 6 dígitos de la organización), quién lo envió, su correo o usuario, la organización y el navegador o app que usó.

Los mensajes del alumno están a la izquierda; las respuestas de soporte, a la derecha en naranja. Los cambios de estado aparecen como líneas grises pequeñas.

![Un ticket abierto por soporte con los datos del alumno y la conversación](../libs/tenant/src/assets/support-guide/staff-3-ticket.png)

### 4. Responde y elige el estado

Escribe tu respuesta en “Reply to the learner”. Di qué debe probar o qué necesitas exactamente.

En “Then set status” elige lo que sigue. Empieza en “Waiting on learner”, que es lo correcto si le preguntaste algo. Elige “Resolved” si lo arreglaste o “Working on it” si todavía lo estás revisando.

Toca “Send reply”. El alumno lo ve en su página “Support” y, si tiene correo, recibe un aviso.

![La caja de respuesta con el menú Then set status y el botón Send reply](../libs/tenant/src/assets/support-guide/staff-4-reply.png)

### 5. Cambia el estado sin escribir

Deja la caja vacía, elige un estado y toca “Change status”. Por ejemplo, marca un ticket “Working on it” para que el alumno sepa que alguien lo tiene.

Cada cambio de estado queda guardado en el ticket y en el registro de auditoría, con quién y cuándo.

![La caja de respuesta vacía con el botón Change status](../libs/tenant/src/assets/support-guide/staff-5-status-only.png)

### Qué estado usar

|                        |                                                                           |
| ---------------------- | ------------------------------------------------------------------------- |
| **Open**               | Nuevo, o el alumno respondió. Nadie lo ha tomado todavía.                 |
| **Working on it**      | Lo tienes tú y lo estás revisando.                                        |
| **Waiting on learner** | Le preguntaste algo al alumno. Su portal muestra “Waiting on you”.        |
| **Resolved**           | Lo arreglaste o lo respondiste. Si el alumno contesta, se vuelve a abrir. |
| **Closed**             | Terminado (el alumno también puede cerrar los suyos).                     |

### Bueno saber

**¿Quién responde: el administrador de la organización o Soteria Forge?**

Los dos pueden. Cada ticket envía un correo a la dirección de soporte de Soteria Forge. Los administradores ven y responden los tickets de su organización en la app de administración; activa FORGE_SUPPORT_NOTIFY_TENANT_ADMINS en el servidor para que también reciban correo.

**El alumno no tiene correo.**

Quienes entran con usuario y PIN solo ven las respuestas en su página “Support”. Si es urgente, avisa a su supervisor.

**¿Puedo borrar un ticket?**

No. Los tickets son un registro. Ciérralo.

**No llegan los correos.**

Los correos de tickets usan el correo saliente del servidor. Mientras no esté configurado, los tickets funcionan igual: revisa esta bandeja.
