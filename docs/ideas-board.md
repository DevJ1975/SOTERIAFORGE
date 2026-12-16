# Ideas board: how-to wiki

People at a company share ideas to make work safer and better on the **Ideas board** in
the learner portal. Everyone at that company sees the board, votes and comments; the
company's admins answer each idea with a status and a response. Ideas, votes and
comments are stored in the database (`backend/apps/suggestions`), under row-level
security like every tenant table, so one company never sees another company's board.

The same guide, with the same pictures, is inside the apps:

| Who                     | Where                                                        | Guide          |
| ----------------------- | ------------------------------------------------------------ | -------------- |
| Learners                | Learner portal, **Ideas** in the menu (`/ideas`)             | `/ideas/guide` |
| Company admins          | Admin app, **Ideas board** card and section menu (`/ideas`)  | `/ideas/guide` |
| Soteria Forge (console) | Platform console, **Ideas and app feedback** card (`/ideas`) | `/ideas/guide` |

## Setup on the server

Nothing to set. The new tables arrive with the next `deploy.sh` (migrations
`suggestions 0001-0002` and `gamification 0009`).

| Setting (`deploy/vps/.env`)             | What it does                                                                              |
| --------------------------------------- | ----------------------------------------------------------------------------------------- |
| `FORGE_SUGGESTIONS_SAFETY_EMAIL_ADMINS` | On unless set to `false`. Emails every admin of a company about each new **Safety** idea. |

Emails go through the server's normal outgoing email. If that isn't working, nothing is
lost: the board is the record. Learners who sign in with a username and PIN have no
email, so they see updates on the board (the **Update** tag under **My ideas**).

## Rules the system follows

- **Topics:** Safety at my site, Training or a course idea, Making work better, This app.
- **Statuses:** New, Under review, Planned, Done, Not now. Only admins change them.
  Each change adds a note to the idea's comments and is in the audit log.
- **Who moderates:** a company's admins (their own company) and Soteria Forge
  superadmins (any company). Instructors post, vote and comment like everyone else.
- **Votes:** one per person per idea, can be taken back. Done, Not now, hidden and
  joined ideas take no votes. Superadmins can read but not vote.
- **Numbers:** each company counts its own ideas, #1, #2, ... Never reused.
- **Editing:** the author can edit or withdraw an idea only while it is New and not
  hidden. After that, comments only.
- **Joining duplicates:** votes move to the main idea; a person who voted for both counts once.
- **Hiding:** a hidden idea or comment is never deleted. The author still sees their
  hidden idea, with the reason; admins see it under **Hidden or joined**.
- **XP:** an admin marking a _named_ idea Done gives its author 100 XP, once per idea.
  Anonymous ideas earn nothing, because an XP record would name the author.
- **Emails:** the author gets one email when an admin changes their idea (status,
  response, official comment, join or hide). Every admin gets an email about each new
  Safety idea.

### Anonymous posts (Jay's decision, 2026-12-16: "hidden name, private link")

An anonymous idea or comment shows as "Anonymous" to everyone: coworkers, company
admins and the Soteria Forge console. The database keeps a private link to the author
(`author` on the row) so they can find it under **My ideas**, edit it while it is New,
and get status emails. That link is never sent by the API to anyone but the author
(as `mine: true`), never written as the actor of an audit entry, and never put in an
email to anyone else. No name is stored on an anonymous row (`author_name` is blank).
The form tells people exactly this. `backend/tests/test_suggestions.py` checks it.

### Safety wording

The red callout on Safety ideas and the short reminder are in
`libs/tenant/src/lib/ideas-safety.ts`. They were checked with the CSP safety content
review on 2026-12-16, which changed four things:

1. **Emergency first.** "Someone hurt, a fire or a chemical leak: call 911 or your
   site's emergency number first" moved to the top of the list.
2. **Say stop.** Added "If someone is about to get hurt, say stop" before "tell your
   supervisor right away".
3. **Don't stand guard.** "Keep people away from the hazard until it is handled" became
   "Warn people nearby. Stay out of danger yourself", so nobody waits next to a leak.
4. **No promises the system can't keep.** "Admins get an email about every safety
   idea" became "Admins read it, but not always right away" (the email can be off or
   fail), and the reporting-rights line now states the law ("OSHA rules protect your
   right to report a hazard", OSH Act section 11(c)). Have counsel confirm the wording
   for state-plan states.

## API (for the iPad app and other clients)

All under `/api/suggestions`, signed in, scoped to the caller's company.

| Method and path                                                            | What it does                                                         |
| -------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `GET options`                                                              | Topics, statuses, `canModerate`, `doneXp`                            |
| `GET ?sort=top\|new\|active&status=&category=&q=`                          | The board (`&mine=1`: the caller's own, including hidden and joined) |
| `POST` `{title, body, category, location, anonymous}`                      | Post an idea                                                         |
| `GET <id>`                                                                 | One idea with comments and `canModerate`                             |
| `PATCH <id>` / `DELETE <id>`                                               | Author edits or withdraws (only while New)                           |
| `POST <id>/vote` `{vote: true\|false}`                                     | Vote or take the vote back                                           |
| `POST <id>/comments` `{body, anonymous}`                                   | Comment (admins' comments are official, never anonymous)             |
| `POST <id>/comments/<cid>/hide` `{hidden}`                                 | Admins hide or show a comment                                        |
| `POST <id>/moderate` `{status, response, hidden, hiddenReason, mergeInto}` | Admins, any mix in one request                                       |
| `GET manage?view=board\|hidden\|all&tenant=`                               | Admins' list with counts; superadmins see every company              |

## Re-taking the screenshots

The pictures are in `libs/tenant/src/assets/ideas-guide/` (1400 px wide desktop, folded
iPhone Duo at 466 x 678 pt). They were taken from the real apps running locally with
Playwright. Keep the file names: the guide text in
`libs/tenant/src/lib/ideas-guide-content.ts` refers to them, and the rest of this page
is generated from that file.

## How to use the Ideas board

_For learners_

The Ideas board is where you share ideas to make work safer and better at your company. Everyone at your company can see the ideas, vote for the ones they want and comment. Your company’s admins answer each idea and tell you what they will do. This guide shows each step with a picture.

### 1. Open Ideas

Tap or click Ideas in the menu. On a computer the menu is on the left. On a phone, including a folded iPhone Duo, it is the bar at the bottom of the screen.

You see everyone’s ideas, with the most votes at the top. Each card shows its number (like #12), its topic, its status and who posted it.

![The Ideas board with a list of ideas, each with a vote button](../libs/tenant/src/assets/ideas-guide/learner-1-board.png)

### 2. Vote for the ideas you want

Tap the arrow with the number on the left of an idea to vote for it. It turns orange when you have voted. Tap it again to take your vote back.

You get one vote per idea. Ideas that are Done or Not now can’t get votes.

Use Topic, Status, Sort and Search to find ideas. Type a number like #12 to jump to one.

![An idea card with the vote button turned orange and the filters above the list](../libs/tenant/src/assets/ideas-guide/learner-2-vote.png)

### 3. Post your own idea

Tap Post an idea. Pick what it is about: Safety at my site, Training or a course idea, Making work better, or This app.

Give it a short title, then tell us more: what the problem is and what you would change. Add where it is if that helps (a building, line, aisle or dock door).

Tap Post idea.

![The Post an idea form with the four topics, title, details and where](../libs/tenant/src/assets/ideas-guide/learner-3-post.png)

### 4. Safety ideas: urgent hazards can’t wait

When you pick Safety at my site, a red box shows what to do if someone could get hurt right now. Read it before you write.

Someone hurt, a fire or a chemical leak: call 911 or your site’s emergency number first.

If someone is about to get hurt, say stop. Then tell your supervisor or lead in person or by phone right away.

Warn people nearby. Stay out of danger yourself.

The board is for ideas that make work safer over time. Admins read it, but not always right away.

![The red box that shows when Safety at my site is picked](../libs/tenant/src/assets/ideas-guide/learner-4-safety.png)

### 5. Post anonymously if you want to

Tick Post anonymously before you post. Your name won’t show anywhere in the app: not to coworkers and not to your company’s admins. The idea shows as “Anonymous”.

Soteria Forge privately keeps a link to you, so you can still find the idea under My ideas and get an email when it changes (if you have an email on file). Anonymous ideas don’t earn XP.

If you write details only you would know, people may still guess who wrote it.

You can also comment anonymously: tick Comment anonymously under the comment box.

![The Post anonymously box ticked, with what it means](../libs/tenant/src/assets/ideas-guide/learner-5-anonymous.png)

### 6. Follow your idea

Open your idea to see its status, the response from your company and the comments. The company’s answers are on the right in orange and marked Official.

Tap My ideas at the top of the board to see only yours. An orange Update tag means an admin changed something since you last looked.

Until your company starts on it (while it is New), you can tap Edit to change it, or Withdraw to delete it. After that, add a comment instead.

When your company marks a named idea Done, you earn XP.

![One idea with its status, the company response and comments](../libs/tenant/src/assets/ideas-guide/learner-6-idea.png)

### 7. Works the same on a folded iPhone Duo

Everything above works on your phone. Folded, the ideas stack in one column and the menu is at the bottom. Open, you get more room.

![The Ideas board on a folded iPhone Duo](../libs/tenant/src/assets/ideas-guide/learner-7-folded.png)

### What each status means

- **New**: Posted. Your company has not looked at it yet.
- **Under review**: Your company is looking into it.
- **Planned**: Your company plans to do it.
- **Done**: It’s done. If you posted it with your name, you earn XP.
- **Not now**: Not now. Read the response to see why.

### Questions

**Who can see my idea?**

Everyone at your company who uses Soteria Forge, and your company’s admins. People at other companies can’t. App feedback (This app) is also read by the Soteria Forge team.

**Is anonymous really anonymous?**

Your name is never shown in the app, in reports or in emails to anyone else, and admins can’t look it up in the app. The system keeps a private link so you get updates. Details in what you write can still give you away, so leave out anything only you would know.

**I see a hazard that could hurt someone today. Should I post it?**

Tell your supervisor or lead right away, in person or by phone. If someone is hurt, or there is a fire or a chemical leak, call 911 or your site’s emergency number first. You can post an idea later to stop it from happening again.

**Why was my idea taken off the board?**

An admin hid it. Open it from My ideas to read the reason. Only you and the admins can still see it.

**Why does my idea say “Joined with #14”?**

Someone posted the same idea, so an admin joined them. Your vote moved to #14. Follow #14 for news.

**I need help with a problem, not an idea.**

Use Support in the menu to open a ticket. Ideas are for making things better; tickets are for getting help.

## Cómo usar el tablero de ideas (Ideas) (Español)

_Para alumnos_

El tablero “Ideas” es donde compartes ideas para que el trabajo en tu empresa sea más seguro y mejor. Todos en tu empresa pueden ver las ideas, votar por las que quieren y comentar. Los administradores de tu empresa responden cada idea y te dicen qué van a hacer. Esta guía muestra cada paso con una imagen.

### 1. Abre Ideas

Toca o haz clic en “Ideas” en el menú. En una computadora el menú está a la izquierda. En un teléfono, incluido el iPhone Duo cerrado, es la barra de la parte de abajo.

Verás las ideas de todos, con las más votadas arriba. Cada tarjeta muestra su número (como #12), su tema, su estado y quién la publicó.

![El tablero Ideas con una lista de ideas, cada una con un botón para votar](../libs/tenant/src/assets/ideas-guide/learner-1-board.png)

### 2. Vota por las ideas que quieres

Toca la flecha con el número a la izquierda de una idea para votar por ella. Se pone naranja cuando ya votaste. Tócala otra vez para quitar tu voto.

Tienes un voto por idea. Las ideas en “Done” o “Not now” ya no reciben votos.

Usa “Topic”, “Status”, “Sort” y “Search” para encontrar ideas. Escribe un número como #12 para ir directo a una.

![Una tarjeta de idea con el botón de voto en naranja y los filtros arriba de la lista](../libs/tenant/src/assets/ideas-guide/learner-2-vote.png)

### 3. Publica tu propia idea

Toca “Post an idea”. Elige de qué se trata: “Safety at my site” (seguridad en mi sitio), “Training or a course idea” (capacitación o un curso), “Making work better” (mejorar el trabajo) o “This app” (esta aplicación).

Ponle un título corto y luego cuéntanos más: cuál es el problema y qué cambiarías. Agrega dónde es si ayuda (un edificio, una línea, un pasillo o una puerta del muelle).

Toca “Post idea”.

![El formulario Post an idea con los cuatro temas, el título, los detalles y dónde](../libs/tenant/src/assets/ideas-guide/learner-3-post.png)

### 4. Ideas de seguridad: un peligro urgente no puede esperar

Cuando eliges “Safety at my site”, aparece un cuadro rojo que dice qué hacer si alguien podría lastimarse ahora mismo. Léelo antes de escribir.

Si alguien está herido, hay un incendio o una fuga química: llama primero al 911 o al número de emergencia de tu sitio.

Si alguien está a punto de lastimarse, di “alto”. Luego avisa a tu supervisor o líder de inmediato, en persona o por teléfono.

Avisa a la gente cerca. No te pongas en peligro.

El tablero es para ideas que hacen el trabajo más seguro con el tiempo. Los administradores lo leen, pero no siempre de inmediato.

![El cuadro rojo que aparece al elegir Safety at my site](../libs/tenant/src/assets/ideas-guide/learner-4-safety.png)

### 5. Publica de forma anónima si quieres

Marca “Post anonymously” antes de publicar. Tu nombre no aparece en ninguna parte de la aplicación: ni para tus compañeros ni para los administradores de tu empresa. La idea aparece como “Anonymous”.

Soteria Forge guarda en privado un enlace contigo, para que puedas encontrar la idea en “My ideas” y recibir un correo cuando cambie (si tienes correo registrado). Las ideas anónimas no ganan XP.

Si escribes detalles que solo tú sabes, otros podrían adivinar quién la escribió.

También puedes comentar de forma anónima: marca “Comment anonymously” debajo de la caja de comentarios.

![La casilla Post anonymously marcada, con lo que significa](../libs/tenant/src/assets/ideas-guide/learner-5-anonymous.png)

### 6. Sigue tu idea

Abre tu idea para ver su estado, la respuesta de tu empresa y los comentarios. Las respuestas de la empresa están a la derecha en naranja y marcadas “Official”.

Toca “My ideas” arriba del tablero para ver solo las tuyas. La etiqueta naranja “Update” significa que un administrador cambió algo desde la última vez que la viste.

Mientras tu empresa no empiece con ella (mientras esté en “New”), puedes tocar “Edit” para cambiarla o “Withdraw” para borrarla. Después, agrega un comentario.

Cuando tu empresa marca como “Done” una idea publicada con tu nombre, ganas XP.

![Una idea con su estado, la respuesta de la empresa y los comentarios](../libs/tenant/src/assets/ideas-guide/learner-6-idea.png)

### 7. Funciona igual en el iPhone Duo cerrado

Todo lo anterior funciona en tu teléfono. Cerrado, las ideas se ven en una columna y el menú está abajo. Abierto, tienes más espacio.

![El tablero Ideas en un iPhone Duo cerrado](../libs/tenant/src/assets/ideas-guide/learner-7-folded.png)

### Qué significa cada estado

- **New (Nueva)**: Publicada. Tu empresa todavía no la ha revisado.
- **Under review (En revisión)**: Tu empresa la está analizando.
- **Planned (Planeada)**: Tu empresa planea hacerla.
- **Done (Hecha)**: Ya está hecha. Si la publicaste con tu nombre, ganas XP.
- **Not now (Ahora no)**: Ahora no. Lee la respuesta para saber por qué.

### Preguntas

**¿Quién puede ver mi idea?**

Todos en tu empresa que usan Soteria Forge y los administradores de tu empresa. Las personas de otras empresas no. Los comentarios sobre la aplicación (“This app”) también los lee el equipo de Soteria Forge.

**¿De verdad es anónimo?**

Tu nombre nunca aparece en la aplicación, en reportes ni en correos a otras personas, y los administradores no pueden buscarlo en la aplicación. El sistema guarda un enlace privado para enviarte novedades. Lo que escribes puede delatarte, así que no pongas cosas que solo tú sabes.

**Veo un peligro que podría lastimar a alguien hoy. ¿Lo publico?**

Avisa a tu supervisor o líder de inmediato, en persona o por teléfono. Si alguien está herido, o hay un incendio o una fuga química, llama primero al 911 o al número de emergencia de tu sitio. Después puedes publicar una idea para que no vuelva a pasar.

**¿Por qué quitaron mi idea del tablero?**

Un administrador la ocultó. Ábrela desde “My ideas” para leer el motivo. Solo tú y los administradores todavía pueden verla.

**¿Por qué mi idea dice “Joined with #14”?**

Alguien publicó la misma idea, así que un administrador las unió. Tu voto pasó a la #14. Sigue la #14 para ver novedades.

**Necesito ayuda con un problema, no es una idea.**

Usa “Support” en el menú para abrir un ticket. Las ideas son para mejorar; los tickets son para pedir ayuda.

## How to run your company’s Ideas board

_For admins and the Soteria Forge console_

Your people post ideas on the Ideas board in their learner portal: safety at their site, training, better ways to work, and feedback on the app. You answer them here. Every answer you give is seen by the whole company, so a quick, honest response does a lot for trust. This guide shows each step with a picture.

### 1. Open the Ideas board

Choose Ideas board on the dashboard or in the section menu.

The list opens on New ideas: the ones nobody has answered yet. The Status menu shows how many ideas are in each status. Use Topic, Sort and Search to narrow it down.

Every new Safety idea is also emailed to all of your company’s admins, so it doesn’t wait for someone to open the board.

![The admin Ideas board list with New ideas and status counts](../libs/tenant/src/assets/ideas-guide/staff-1-list.png)

### 2. Set the status and write a response

Open an idea. In Manage this idea, pick a status: New, Under review, Planned, Done or Not now.

Write a response everyone sees: what you will do and when, or why not now. A short “thanks, here’s why” is better than silence.

Tap Save status and response. The person who posted it gets one email with both (anonymous posters too, without anyone seeing who they are). The idea also gets a note in its comments.

Marking an idea Done gives the person who posted it 100 XP, unless they posted anonymously.

![The Manage this idea panel with status and response](../libs/tenant/src/assets/ideas-guide/staff-2-manage.png)

### 3. Comment as your company

Use the comment box at the bottom to ask a question or give an update. Your comments are marked Official and show your name and “(your company)”. Admins can’t comment anonymously.

![An official comment from an admin on the right in orange](../libs/tenant/src/assets/ideas-guide/staff-3-comment.png)

### 4. Join duplicates

If two ideas say the same thing, open the newer one, open Join with another idea (duplicate), type the number of the main idea (for example 14) and tap Join into #14.

The votes move to the main idea, and anyone who voted for both counts once. The duplicate leaves the board and points to the main idea.

![The Join with another idea section with an idea number typed in](../libs/tenant/src/assets/ideas-guide/staff-4-merge.png)

### 5. Take an idea or a comment off the board

For a post that doesn’t belong (a personal complaint, a name-and-shame, something rude), open Take it off the board, write a reason and tap Hide this idea. Only the person who posted it and the admins can still see it, with your reason.

To hide one comment, tap Hide comment under it. Hidden things are never deleted: tap Show it again or Show comment to undo.

Find hidden and joined ideas under Hidden or joined at the top of the list.

![The Take it off the board section and a Hide comment link](../libs/tenant/src/assets/ideas-guide/staff-5-hide.png)

### What each status tells your people

- **New**: Nobody has answered it yet. Try to answer within a week.
- **Under review**: You are looking into it.
- **Planned**: You will do it. Say when in the response if you can.
- **Done**: It’s done. The poster gets XP if they used their name.
- **Not now**: Not now. Always say why in the response.

### Questions

**Can I find out who posted an anonymous idea?**

No. The app never shows it to anyone, including admins and Soteria Forge staff, and it isn’t in reports, exports or the audit log. Please don’t try to work it out: people only post safety concerns when they trust that.

**A safety idea describes a hazard that could hurt someone now. What do I do?**

Treat it like any hazard report: check on it today and control the hazard. Then answer the idea so people see it was acted on.

**Who else sees “This app” ideas?**

The Soteria Forge team reads them in its console, so feedback about the app reaches us without you passing it on. You can still answer them for your people.

**Can instructors manage the board?**

Not yet. Only your company’s admins can set statuses, respond, join and hide. Instructors can post, vote and comment like everyone else.

**Can I stop the safety emails?**

Not for one company on its own yet. The email is on for every company, because a hazard someone took the time to write down shouldn’t wait. Soteria Forge support can turn it off for the whole platform if it ever needs to.

## Cómo administrar el tablero de ideas de tu empresa (Español)

_Para administradores_

Tu gente publica ideas en el tablero “Ideas” de su portal: seguridad en su sitio, capacitación, mejores formas de trabajar y comentarios sobre la aplicación. Tú las respondes aquí. Toda la empresa ve tus respuestas, así que una respuesta rápida y honesta ayuda mucho a la confianza. Esta guía muestra cada paso con una imagen.

### 1. Abre el tablero de ideas

Elige “Ideas board” en el panel o en el menú de secciones.

La lista se abre en las ideas nuevas (“New”): las que nadie ha respondido. El menú “Status” muestra cuántas ideas hay en cada estado. Usa “Topic”, “Sort” y “Search” para filtrar.

Cada idea nueva de seguridad (“Safety”) también llega por correo a todos los administradores de tu empresa, para que no espere a que alguien abra el tablero.

![La lista de ideas del administrador con las ideas New y el conteo por estado](../libs/tenant/src/assets/ideas-guide/staff-1-list.png)

### 2. Cambia el estado y escribe una respuesta

Abre una idea. En “Manage this idea”, elige un estado: “New”, “Under review”, “Planned”, “Done” o “Not now”.

Escribe una respuesta que todos ven: qué van a hacer y cuándo, o por qué ahora no. Un breve “gracias, y esta es la razón” es mejor que el silencio.

Toca “Save status and response”. Quien la publicó recibe un solo correo con las dos cosas (también quien publicó de forma anónima, sin que nadie vea quién es). La idea también recibe una nota en sus comentarios.

Marcar una idea como “Done” le da 100 XP a quien la publicó, salvo que la haya publicado de forma anónima.

![El panel Manage this idea con el estado y la respuesta](../libs/tenant/src/assets/ideas-guide/staff-2-manage.png)

### 3. Comenta en nombre de tu empresa

Usa la caja de comentarios de abajo para hacer una pregunta o dar una novedad. Tus comentarios se marcan “Official” y muestran tu nombre y “(your company)”. Los administradores no pueden comentar de forma anónima.

![Un comentario oficial de un administrador a la derecha en naranja](../libs/tenant/src/assets/ideas-guide/staff-3-comment.png)

### 4. Une las ideas repetidas

Si dos ideas dicen lo mismo, abre la más nueva, abre “Join with another idea (duplicate)”, escribe el número de la idea principal (por ejemplo 14) y toca “Join into #14”.

Los votos pasan a la idea principal, y quien votó por las dos cuenta una sola vez. La repetida sale del tablero y apunta a la principal.

![La sección Join with another idea con un número de idea escrito](../libs/tenant/src/assets/ideas-guide/staff-4-merge.png)

### 5. Quita una idea o un comentario del tablero

Para una publicación que no corresponde (una queja personal, señalar a alguien, algo grosero), abre “Take it off the board”, escribe el motivo y toca “Hide this idea”. Solo quien la publicó y los administradores pueden verla, con tu motivo.

Para ocultar un comentario, toca “Hide comment” debajo de él. Nada oculto se borra: toca “Show it again” o “Show comment” para deshacerlo.

Encuentra las ideas ocultas y unidas en “Hidden or joined”, arriba de la lista.

![La sección Take it off the board y el enlace Hide comment](../libs/tenant/src/assets/ideas-guide/staff-5-hide.png)

### Qué le dice cada estado a tu gente

- **New (Nueva)**: Nadie la ha respondido. Intenta responder en una semana.
- **Under review (En revisión)**: La estás analizando.
- **Planned (Planeada)**: La van a hacer. Di cuándo en la respuesta si puedes.
- **Done (Hecha)**: Ya está hecha. Quien la publicó gana XP si usó su nombre.
- **Not now (Ahora no)**: Ahora no. Siempre explica por qué en la respuesta.

### Preguntas

**¿Puedo saber quién publicó una idea anónima?**

No. La aplicación nunca lo muestra a nadie, ni a los administradores ni al personal de Soteria Forge, y no está en reportes, exportaciones ni en el registro de auditoría. Por favor no intentes adivinarlo: la gente solo reporta preocupaciones de seguridad cuando confía en eso.

**Una idea de seguridad describe un peligro que podría lastimar a alguien ahora. ¿Qué hago?**

Trátala como cualquier reporte de peligro: revísalo hoy y controla el peligro. Luego responde la idea para que la gente vea que se actuó.

**¿Quién más ve las ideas de “This app”?**

El equipo de Soteria Forge las lee en su consola, así que los comentarios sobre la aplicación nos llegan sin que tengas que reenviarlos. Tú también puedes responderlas para tu gente.

**¿Los instructores pueden administrar el tablero?**

Todavía no. Solo los administradores de tu empresa pueden cambiar estados, responder, unir y ocultar. Los instructores pueden publicar, votar y comentar como todos.

**¿Puedo desactivar los correos de seguridad?**

Todavía no se puede para una sola empresa. El correo está activado para todas, porque un peligro que alguien se tomó el tiempo de escribir no debe esperar. El soporte de Soteria Forge puede apagarlo para toda la plataforma si alguna vez hace falta.
