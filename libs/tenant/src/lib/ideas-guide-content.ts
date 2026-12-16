/*
 * The how-to guide for the Ideas board, in English and Spanish, with a screenshot for
 * every step. Same shape and same page as the support guide (support-guide.component
 * picks the topic from the route). Screenshots live in libs/tenant/src/assets/ideas-guide
 * (served at assets/ideas-guide/). Keep the words true to the screens: re-take the
 * screenshots when the pages change (docs/ideas-board.md says how).
 *
 * Spanish uses "tú", like the learner app's es.json, and quotes the English button
 * labels because the app's buttons are in English.
 */

import type { Guide, GuideAudience, GuideLang } from './support-guide-content';
import { SAFETY_CALLOUT } from './ideas-safety';

const LEARNER_EN: Guide = {
  title: 'How to use the Ideas board',
  intro:
    'The Ideas board is where you share ideas to make work safer and better at your company. Everyone at your company can see the ideas, vote for the ones they want and comment. Your company’s admins answer each idea and tell you what they will do. This guide shows each step with a picture.',
  steps: [
    {
      title: '1. Open Ideas',
      text: [
        'Tap or click Ideas in the menu. On a computer the menu is on the left. On a phone, including a folded iPhone Duo, it is the bar at the bottom of the screen.',
        'You see everyone’s ideas, with the most votes at the top. Each card shows its number (like #12), its topic, its status and who posted it.',
      ],
      shot: 'learner-1-board.png',
      alt: 'The Ideas board with a list of ideas, each with a vote button',
    },
    {
      title: '2. Vote for the ideas you want',
      text: [
        'Tap the arrow with the number on the left of an idea to vote for it. It turns orange when you have voted. Tap it again to take your vote back.',
        'You get one vote per idea. Ideas that are Done or Not now can’t get votes.',
        'Use Topic, Status, Sort and Search to find ideas. Type a number like #12 to jump to one.',
      ],
      shot: 'learner-2-vote.png',
      alt: 'An idea card with the vote button turned orange and the filters above the list',
    },
    {
      title: '3. Post your own idea',
      text: [
        'Tap Post an idea. Pick what it is about: Safety at my site, Training or a course idea, Making work better, or This app.',
        'Give it a short title, then tell us more: what the problem is and what you would change. Add where it is if that helps (a building, line, aisle or dock door).',
        'Tap Post idea.',
      ],
      shot: 'learner-3-post.png',
      alt: 'The Post an idea form with the four topics, title, details and where',
    },
    {
      title: '4. Safety ideas: urgent hazards can’t wait',
      text: [
        'When you pick Safety at my site, a red box shows what to do if someone could get hurt right now. Read it before you write.',
        ...SAFETY_CALLOUT.points,
        'The board is for ideas that make work safer over time. Admins read it, but not always right away.',
      ],
      shot: 'learner-4-safety.png',
      alt: 'The red box that shows when Safety at my site is picked',
    },
    {
      title: '5. Post anonymously if you want to',
      text: [
        'Tick Post anonymously before you post. Your name won’t show anywhere in the app: not to coworkers and not to your company’s admins. The idea shows as “Anonymous”.',
        'Soteria Forge privately keeps a link to you, so you can still find the idea under My ideas and get an email when it changes (if you have an email on file). Anonymous ideas don’t earn XP.',
        'If you write details only you would know, people may still guess who wrote it.',
        'You can also comment anonymously: tick Comment anonymously under the comment box.',
      ],
      shot: 'learner-5-anonymous.png',
      alt: 'The Post anonymously box ticked, with what it means',
    },
    {
      title: '6. Follow your idea',
      text: [
        'Open your idea to see its status, the response from your company and the comments. The company’s answers are on the right in orange and marked Official.',
        'Tap My ideas at the top of the board to see only yours. An orange Update tag means an admin changed something since you last looked.',
        'Until your company starts on it (while it is New), you can tap Edit to change it, or Withdraw to delete it. After that, add a comment instead.',
        'When your company marks a named idea Done, you earn XP.',
      ],
      shot: 'learner-6-idea.png',
      alt: 'One idea with its status, the company response and comments',
    },
    {
      title: '7. Works the same on a folded iPhone Duo',
      text: [
        'Everything above works on your phone. Folded, the ideas stack in one column and the menu is at the bottom. Open, you get more room.',
      ],
      shot: 'learner-7-folded.png',
      alt: 'The Ideas board on a folded iPhone Duo',
    },
  ],
  statusTitle: 'What each status means',
  statuses: [
    { name: 'New', meaning: 'Posted. Your company has not looked at it yet.' },
    { name: 'Under review', meaning: 'Your company is looking into it.' },
    { name: 'Planned', meaning: 'Your company plans to do it.' },
    { name: 'Done', meaning: 'It’s done. If you posted it with your name, you earn XP.' },
    { name: 'Not now', meaning: 'Not now. Read the response to see why.' },
  ],
  faqTitle: 'Questions',
  faq: [
    {
      q: 'Who can see my idea?',
      a: 'Everyone at your company who uses Soteria Forge, and your company’s admins. People at other companies can’t. App feedback (This app) is also read by the Soteria Forge team.',
    },
    {
      q: 'Is anonymous really anonymous?',
      a: 'Your name is never shown in the app, in reports or in emails to anyone else, and admins can’t look it up in the app. The system keeps a private link so you get updates. Details in what you write can still give you away, so leave out anything only you would know.',
    },
    {
      q: 'I see a hazard that could hurt someone today. Should I post it?',
      a: 'Tell your supervisor or lead right away, in person or by phone. If someone is hurt, or there is a fire or a chemical leak, call 911 or your site’s emergency number first. You can post an idea later to stop it from happening again.',
    },
    {
      q: 'Why was my idea taken off the board?',
      a: 'An admin hid it. Open it from My ideas to read the reason. Only you and the admins can still see it.',
    },
    {
      q: 'Why does my idea say “Joined with #14”?',
      a: 'Someone posted the same idea, so an admin joined them. Your vote moved to #14. Follow #14 for news.',
    },
    {
      q: 'I need help with a problem, not an idea.',
      a: 'Use Support in the menu to open a ticket. Ideas are for making things better; tickets are for getting help.',
    },
  ],
};

const LEARNER_ES: Guide = {
  title: 'Cómo usar el tablero de ideas (Ideas)',
  intro:
    'El tablero “Ideas” es donde compartes ideas para que el trabajo en tu empresa sea más seguro y mejor. Todos en tu empresa pueden ver las ideas, votar por las que quieren y comentar. Los administradores de tu empresa responden cada idea y te dicen qué van a hacer. Esta guía muestra cada paso con una imagen.',
  steps: [
    {
      title: '1. Abre Ideas',
      text: [
        'Toca o haz clic en “Ideas” en el menú. En una computadora el menú está a la izquierda. En un teléfono, incluido el iPhone Duo cerrado, es la barra de la parte de abajo.',
        'Verás las ideas de todos, con las más votadas arriba. Cada tarjeta muestra su número (como #12), su tema, su estado y quién la publicó.',
      ],
      shot: 'learner-1-board.png',
      alt: 'El tablero Ideas con una lista de ideas, cada una con un botón para votar',
    },
    {
      title: '2. Vota por las ideas que quieres',
      text: [
        'Toca la flecha con el número a la izquierda de una idea para votar por ella. Se pone naranja cuando ya votaste. Tócala otra vez para quitar tu voto.',
        'Tienes un voto por idea. Las ideas en “Done” o “Not now” ya no reciben votos.',
        'Usa “Topic”, “Status”, “Sort” y “Search” para encontrar ideas. Escribe un número como #12 para ir directo a una.',
      ],
      shot: 'learner-2-vote.png',
      alt: 'Una tarjeta de idea con el botón de voto en naranja y los filtros arriba de la lista',
    },
    {
      title: '3. Publica tu propia idea',
      text: [
        'Toca “Post an idea”. Elige de qué se trata: “Safety at my site” (seguridad en mi sitio), “Training or a course idea” (capacitación o un curso), “Making work better” (mejorar el trabajo) o “This app” (esta aplicación).',
        'Ponle un título corto y luego cuéntanos más: cuál es el problema y qué cambiarías. Agrega dónde es si ayuda (un edificio, una línea, un pasillo o una puerta del muelle).',
        'Toca “Post idea”.',
      ],
      shot: 'learner-3-post.png',
      alt: 'El formulario Post an idea con los cuatro temas, el título, los detalles y dónde',
    },
    {
      title: '4. Ideas de seguridad: un peligro urgente no puede esperar',
      text: [
        'Cuando eliges “Safety at my site”, aparece un cuadro rojo que dice qué hacer si alguien podría lastimarse ahora mismo. Léelo antes de escribir.',
        'Si alguien está herido, hay un incendio o una fuga química: llama primero al 911 o al número de emergencia de tu sitio.',
        'Si alguien está a punto de lastimarse, di “alto”. Luego avisa a tu supervisor o líder de inmediato, en persona o por teléfono.',
        'Avisa a la gente cerca. No te pongas en peligro.',
        'El tablero es para ideas que hacen el trabajo más seguro con el tiempo. Los administradores lo leen, pero no siempre de inmediato.',
      ],
      shot: 'learner-4-safety.png',
      alt: 'El cuadro rojo que aparece al elegir Safety at my site',
    },
    {
      title: '5. Publica de forma anónima si quieres',
      text: [
        'Marca “Post anonymously” antes de publicar. Tu nombre no aparece en ninguna parte de la aplicación: ni para tus compañeros ni para los administradores de tu empresa. La idea aparece como “Anonymous”.',
        'Soteria Forge guarda en privado un enlace contigo, para que puedas encontrar la idea en “My ideas” y recibir un correo cuando cambie (si tienes correo registrado). Las ideas anónimas no ganan XP.',
        'Si escribes detalles que solo tú sabes, otros podrían adivinar quién la escribió.',
        'También puedes comentar de forma anónima: marca “Comment anonymously” debajo de la caja de comentarios.',
      ],
      shot: 'learner-5-anonymous.png',
      alt: 'La casilla Post anonymously marcada, con lo que significa',
    },
    {
      title: '6. Sigue tu idea',
      text: [
        'Abre tu idea para ver su estado, la respuesta de tu empresa y los comentarios. Las respuestas de la empresa están a la derecha en naranja y marcadas “Official”.',
        'Toca “My ideas” arriba del tablero para ver solo las tuyas. La etiqueta naranja “Update” significa que un administrador cambió algo desde la última vez que la viste.',
        'Mientras tu empresa no empiece con ella (mientras esté en “New”), puedes tocar “Edit” para cambiarla o “Withdraw” para borrarla. Después, agrega un comentario.',
        'Cuando tu empresa marca como “Done” una idea publicada con tu nombre, ganas XP.',
      ],
      shot: 'learner-6-idea.png',
      alt: 'Una idea con su estado, la respuesta de la empresa y los comentarios',
    },
    {
      title: '7. Funciona igual en el iPhone Duo cerrado',
      text: [
        'Todo lo anterior funciona en tu teléfono. Cerrado, las ideas se ven en una columna y el menú está abajo. Abierto, tienes más espacio.',
      ],
      shot: 'learner-7-folded.png',
      alt: 'El tablero Ideas en un iPhone Duo cerrado',
    },
  ],
  statusTitle: 'Qué significa cada estado',
  statuses: [
    { name: 'New (Nueva)', meaning: 'Publicada. Tu empresa todavía no la ha revisado.' },
    { name: 'Under review (En revisión)', meaning: 'Tu empresa la está analizando.' },
    { name: 'Planned (Planeada)', meaning: 'Tu empresa planea hacerla.' },
    { name: 'Done (Hecha)', meaning: 'Ya está hecha. Si la publicaste con tu nombre, ganas XP.' },
    { name: 'Not now (Ahora no)', meaning: 'Ahora no. Lee la respuesta para saber por qué.' },
  ],
  faqTitle: 'Preguntas',
  faq: [
    {
      q: '¿Quién puede ver mi idea?',
      a: 'Todos en tu empresa que usan Soteria Forge y los administradores de tu empresa. Las personas de otras empresas no. Los comentarios sobre la aplicación (“This app”) también los lee el equipo de Soteria Forge.',
    },
    {
      q: '¿De verdad es anónimo?',
      a: 'Tu nombre nunca aparece en la aplicación, en reportes ni en correos a otras personas, y los administradores no pueden buscarlo en la aplicación. El sistema guarda un enlace privado para enviarte novedades. Lo que escribes puede delatarte, así que no pongas cosas que solo tú sabes.',
    },
    {
      q: 'Veo un peligro que podría lastimar a alguien hoy. ¿Lo publico?',
      a: 'Avisa a tu supervisor o líder de inmediato, en persona o por teléfono. Si alguien está herido, o hay un incendio o una fuga química, llama primero al 911 o al número de emergencia de tu sitio. Después puedes publicar una idea para que no vuelva a pasar.',
    },
    {
      q: '¿Por qué quitaron mi idea del tablero?',
      a: 'Un administrador la ocultó. Ábrela desde “My ideas” para leer el motivo. Solo tú y los administradores todavía pueden verla.',
    },
    {
      q: '¿Por qué mi idea dice “Joined with #14”?',
      a: 'Alguien publicó la misma idea, así que un administrador las unió. Tu voto pasó a la #14. Sigue la #14 para ver novedades.',
    },
    {
      q: 'Necesito ayuda con un problema, no es una idea.',
      a: 'Usa “Support” en el menú para abrir un ticket. Las ideas son para mejorar; los tickets son para pedir ayuda.',
    },
  ],
};

const STAFF_EN: Guide = {
  title: 'How to run your company’s Ideas board',
  intro:
    'Your people post ideas on the Ideas board in their learner portal: safety at their site, training, better ways to work, and feedback on the app. You answer them here. Every answer you give is seen by the whole company, so a quick, honest response does a lot for trust. This guide shows each step with a picture.',
  steps: [
    {
      title: '1. Open the Ideas board',
      text: [
        'Choose Ideas board on the dashboard or in the section menu.',
        'The list opens on New ideas: the ones nobody has answered yet. The Status menu shows how many ideas are in each status. Use Topic, Sort and Search to narrow it down.',
        'Every new Safety idea is also emailed to all of your company’s admins, so it doesn’t wait for someone to open the board.',
      ],
      shot: 'staff-1-list.png',
      alt: 'The admin Ideas board list with New ideas and status counts',
    },
    {
      title: '2. Set the status and write a response',
      text: [
        'Open an idea. In Manage this idea, pick a status: New, Under review, Planned, Done or Not now.',
        'Write a response everyone sees: what you will do and when, or why not now. A short “thanks, here’s why” is better than silence.',
        'Tap Save status and response. The person who posted it gets one email with both (anonymous posters too, without anyone seeing who they are). The idea also gets a note in its comments.',
        'Marking an idea Done gives the person who posted it 100 XP, unless they posted anonymously.',
      ],
      shot: 'staff-2-manage.png',
      alt: 'The Manage this idea panel with status and response',
    },
    {
      title: '3. Comment as your company',
      text: [
        'Use the comment box at the bottom to ask a question or give an update. Your comments are marked Official and show your name and “(your company)”. Admins can’t comment anonymously.',
      ],
      shot: 'staff-3-comment.png',
      alt: 'An official comment from an admin on the right in orange',
    },
    {
      title: '4. Join duplicates',
      text: [
        'If two ideas say the same thing, open the newer one, open Join with another idea (duplicate), type the number of the main idea (for example 14) and tap Join into #14.',
        'The votes move to the main idea, and anyone who voted for both counts once. The duplicate leaves the board and points to the main idea.',
      ],
      shot: 'staff-4-merge.png',
      alt: 'The Join with another idea section with an idea number typed in',
    },
    {
      title: '5. Take an idea or a comment off the board',
      text: [
        'For a post that doesn’t belong (a personal complaint, a name-and-shame, something rude), open Take it off the board, write a reason and tap Hide this idea. Only the person who posted it and the admins can still see it, with your reason.',
        'To hide one comment, tap Hide comment under it. Hidden things are never deleted: tap Show it again or Show comment to undo.',
        'Find hidden and joined ideas under Hidden or joined at the top of the list.',
      ],
      shot: 'staff-5-hide.png',
      alt: 'The Take it off the board section and a Hide comment link',
    },
  ],
  statusTitle: 'What each status tells your people',
  statuses: [
    { name: 'New', meaning: 'Nobody has answered it yet. Try to answer within a week.' },
    { name: 'Under review', meaning: 'You are looking into it.' },
    { name: 'Planned', meaning: 'You will do it. Say when in the response if you can.' },
    { name: 'Done', meaning: 'It’s done. The poster gets XP if they used their name.' },
    { name: 'Not now', meaning: 'Not now. Always say why in the response.' },
  ],
  faqTitle: 'Questions',
  faq: [
    {
      q: 'Can I find out who posted an anonymous idea?',
      a: 'No. The app never shows it to anyone, including admins and Soteria Forge staff, and it isn’t in reports, exports or the audit log. Please don’t try to work it out: people only post safety concerns when they trust that.',
    },
    {
      q: 'A safety idea describes a hazard that could hurt someone now. What do I do?',
      a: 'Treat it like any hazard report: check on it today and control the hazard. Then answer the idea so people see it was acted on.',
    },
    {
      q: 'Who else sees “This app” ideas?',
      a: 'The Soteria Forge team reads them in its console, so feedback about the app reaches us without you passing it on. You can still answer them for your people.',
    },
    {
      q: 'Can instructors manage the board?',
      a: 'Not yet. Only your company’s admins can set statuses, respond, join and hide. Instructors can post, vote and comment like everyone else.',
    },
    {
      q: 'Can I stop the safety emails?',
      a: 'Not for one company on its own yet. The email is on for every company, because a hazard someone took the time to write down shouldn’t wait. Soteria Forge support can turn it off for the whole platform if it ever needs to.',
    },
  ],
};

const STAFF_ES: Guide = {
  title: 'Cómo administrar el tablero de ideas de tu empresa',
  intro:
    'Tu gente publica ideas en el tablero “Ideas” de su portal: seguridad en su sitio, capacitación, mejores formas de trabajar y comentarios sobre la aplicación. Tú las respondes aquí. Toda la empresa ve tus respuestas, así que una respuesta rápida y honesta ayuda mucho a la confianza. Esta guía muestra cada paso con una imagen.',
  steps: [
    {
      title: '1. Abre el tablero de ideas',
      text: [
        'Elige “Ideas board” en el panel o en el menú de secciones.',
        'La lista se abre en las ideas nuevas (“New”): las que nadie ha respondido. El menú “Status” muestra cuántas ideas hay en cada estado. Usa “Topic”, “Sort” y “Search” para filtrar.',
        'Cada idea nueva de seguridad (“Safety”) también llega por correo a todos los administradores de tu empresa, para que no espere a que alguien abra el tablero.',
      ],
      shot: 'staff-1-list.png',
      alt: 'La lista de ideas del administrador con las ideas New y el conteo por estado',
    },
    {
      title: '2. Cambia el estado y escribe una respuesta',
      text: [
        'Abre una idea. En “Manage this idea”, elige un estado: “New”, “Under review”, “Planned”, “Done” o “Not now”.',
        'Escribe una respuesta que todos ven: qué van a hacer y cuándo, o por qué ahora no. Un breve “gracias, y esta es la razón” es mejor que el silencio.',
        'Toca “Save status and response”. Quien la publicó recibe un solo correo con las dos cosas (también quien publicó de forma anónima, sin que nadie vea quién es). La idea también recibe una nota en sus comentarios.',
        'Marcar una idea como “Done” le da 100 XP a quien la publicó, salvo que la haya publicado de forma anónima.',
      ],
      shot: 'staff-2-manage.png',
      alt: 'El panel Manage this idea con el estado y la respuesta',
    },
    {
      title: '3. Comenta en nombre de tu empresa',
      text: [
        'Usa la caja de comentarios de abajo para hacer una pregunta o dar una novedad. Tus comentarios se marcan “Official” y muestran tu nombre y “(your company)”. Los administradores no pueden comentar de forma anónima.',
      ],
      shot: 'staff-3-comment.png',
      alt: 'Un comentario oficial de un administrador a la derecha en naranja',
    },
    {
      title: '4. Une las ideas repetidas',
      text: [
        'Si dos ideas dicen lo mismo, abre la más nueva, abre “Join with another idea (duplicate)”, escribe el número de la idea principal (por ejemplo 14) y toca “Join into #14”.',
        'Los votos pasan a la idea principal, y quien votó por las dos cuenta una sola vez. La repetida sale del tablero y apunta a la principal.',
      ],
      shot: 'staff-4-merge.png',
      alt: 'La sección Join with another idea con un número de idea escrito',
    },
    {
      title: '5. Quita una idea o un comentario del tablero',
      text: [
        'Para una publicación que no corresponde (una queja personal, señalar a alguien, algo grosero), abre “Take it off the board”, escribe el motivo y toca “Hide this idea”. Solo quien la publicó y los administradores pueden verla, con tu motivo.',
        'Para ocultar un comentario, toca “Hide comment” debajo de él. Nada oculto se borra: toca “Show it again” o “Show comment” para deshacerlo.',
        'Encuentra las ideas ocultas y unidas en “Hidden or joined”, arriba de la lista.',
      ],
      shot: 'staff-5-hide.png',
      alt: 'La sección Take it off the board y el enlace Hide comment',
    },
  ],
  statusTitle: 'Qué le dice cada estado a tu gente',
  statuses: [
    { name: 'New (Nueva)', meaning: 'Nadie la ha respondido. Intenta responder en una semana.' },
    { name: 'Under review (En revisión)', meaning: 'La estás analizando.' },
    { name: 'Planned (Planeada)', meaning: 'La van a hacer. Di cuándo en la respuesta si puedes.' },
    { name: 'Done (Hecha)', meaning: 'Ya está hecha. Quien la publicó gana XP si usó su nombre.' },
    { name: 'Not now (Ahora no)', meaning: 'Ahora no. Siempre explica por qué en la respuesta.' },
  ],
  faqTitle: 'Preguntas',
  faq: [
    {
      q: '¿Puedo saber quién publicó una idea anónima?',
      a: 'No. La aplicación nunca lo muestra a nadie, ni a los administradores ni al personal de Soteria Forge, y no está en reportes, exportaciones ni en el registro de auditoría. Por favor no intentes adivinarlo: la gente solo reporta preocupaciones de seguridad cuando confía en eso.',
    },
    {
      q: 'Una idea de seguridad describe un peligro que podría lastimar a alguien ahora. ¿Qué hago?',
      a: 'Trátala como cualquier reporte de peligro: revísalo hoy y controla el peligro. Luego responde la idea para que la gente vea que se actuó.',
    },
    {
      q: '¿Quién más ve las ideas de “This app”?',
      a: 'El equipo de Soteria Forge las lee en su consola, así que los comentarios sobre la aplicación nos llegan sin que tengas que reenviarlos. Tú también puedes responderlas para tu gente.',
    },
    {
      q: '¿Los instructores pueden administrar el tablero?',
      a: 'Todavía no. Solo los administradores de tu empresa pueden cambiar estados, responder, unir y ocultar. Los instructores pueden publicar, votar y comentar como todos.',
    },
    {
      q: '¿Puedo desactivar los correos de seguridad?',
      a: 'Todavía no se puede para una sola empresa. El correo está activado para todas, porque un peligro que alguien se tomó el tiempo de escribir no debe esperar. El soporte de Soteria Forge puede apagarlo para toda la plataforma si alguna vez hace falta.',
    },
  ],
};

export const IDEAS_GUIDES: Record<GuideAudience, Record<GuideLang, Guide>> = {
  learner: { en: LEARNER_EN, es: LEARNER_ES },
  staff: { en: STAFF_EN, es: STAFF_ES },
};
