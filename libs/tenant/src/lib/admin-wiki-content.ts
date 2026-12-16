/*
 * The admin app's wiki (route /wiki): one step-by-step guide per page, each with a
 * screenshot, plus FAQs, in English and Spanish. Screenshots live in
 * libs/tenant/src/assets/wiki/admin (served at assets/wiki/admin/); docs/admin-wiki.md
 * says how to re-take them. Keep the words true to the screens: when a page changes,
 * change its guide and its picture in the same pull request.
 * Spanish uses "tú" and quotes the English button labels, like the help center.
 */
import type { WikiArticle, WikiBook, WikiCategory, WikiFaq } from './wiki-types';

const CATEGORIES: readonly WikiCategory[] = [
  { key: 'start', en: 'Getting started', es: 'Primeros pasos' },
  { key: 'people', en: 'People', es: 'Personas' },
  { key: 'content', en: 'Courses and content', es: 'Cursos y contenido' },
  { key: 'assign', en: 'Assigning training', es: 'Asignar formación' },
  { key: 'engage', en: 'Badges, crews and the arcade', es: 'Insignias, cuadrillas y arcade' },
  { key: 'ai', en: 'Ask Forge (AI)', es: 'Ask Forge (IA)' },
  { key: 'reports', en: 'Reports and records', es: 'Informes y registros' },
  { key: 'connect', en: 'Connect other systems', es: 'Conectar otros sistemas' },
  { key: 'settings', en: 'Your organization', es: 'Tu organización' },
  { key: 'security', en: 'Security and support', es: 'Seguridad y soporte' },
];

const ARTICLES: readonly WikiArticle[] = [
  // ───────────────────────── Getting started
  {
    slug: 'find-your-way',
    category: 'start',
    route: '/',
    keywords: ['home', 'menu', 'tenant id', 'inicio', 'menú'],
    en: {
      title: 'Find your way around the admin app',
      summary:
        'What is on the Admin Console home page, where the menu is, and what your Tenant ID is for.',
      steps: [
        {
          title: '1. Open the admin app',
          text: [
            'Sign in at your organization’s admin address (your company name followed by .admin.soteriaforge.online, unless you were given a different one). Use the email and password from your invite.',
            'The Admin Console home page opens. Each tile is one area of the app; click a tile to open it.',
          ],
          shot: 'home.png',
          alt: 'The Admin Console home page with the Tenant ID box and a grid of tiles',
        },
        {
          title: '2. Use the menu',
          text: [
            'The menu across the top lists every area: Home, Wiki & FAQ, Members, Courses, Quizzes and so on. On a computer it wraps onto two rows. On a phone it is one row that scrolls sideways: swipe it to see the rest.',
            'Your account is on the right of the dark top bar: your email, your role, Security (two-step sign-in and password) and Sign out.',
          ],
        },
        {
          title: '3. Know your Tenant ID',
          text: [
            'The box at the top of the home page shows your organization’s 6-digit Tenant ID. Click Copy to copy it.',
            'Course builders type it to connect the Soteria Forge desktop app to your organization. It is not a password: they still sign in with their own account. Support ticket numbers also start with it.',
          ],
        },
        {
          title: '4. It works on a folded iPhone Duo',
          text: [
            'Every page in the admin app works on a phone. Folded, tables scroll sideways inside their box; unfolded, you get the full layout.',
          ],
          shot: 'home-duo-folded.png',
          alt: 'The Admin Console home page on a folded iPhone Duo',
        },
      ],
      tips: [
        'New here? The first time you open Home, a short tour points out the main areas. Run it again any time from "Take the tour" at the bottom of the page.',
        'Instructors use the same app but see fewer areas; the menu only shows what your role can open.',
      ],
    },
    es: {
      title: 'Ubícate en la app de administración',
      summary:
        'Qué hay en la página de inicio "Admin Console", dónde está el menú y para qué sirve tu Tenant ID.',
      steps: [
        {
          title: '1. Abre la app de administración',
          text: [
            'Inicia sesión en la dirección de administración de tu organización (el nombre de tu empresa seguido de .admin.soteriaforge.online, a menos que te hayan dado otra). Usa el correo y la contraseña de tu invitación.',
            'Se abre la página de inicio "Admin Console". Cada mosaico es un área de la app; haz clic en uno para abrirlo.',
          ],
          shot: 'home.png',
          alt: 'La página de inicio Admin Console con el recuadro del Tenant ID y una cuadrícula de mosaicos',
        },
        {
          title: '2. Usa el menú',
          text: [
            'El menú de arriba muestra todas las áreas: Home, Wiki & FAQ, Members, Courses, Quizzes, etc. En la computadora ocupa dos filas. En el teléfono es una sola fila que se desplaza de lado: deslízala para ver el resto.',
            'Tu cuenta está a la derecha de la barra oscura de arriba: tu correo, tu rol, "Security" (inicio de sesión en dos pasos y contraseña) y "Sign out".',
          ],
        },
        {
          title: '3. Conoce tu Tenant ID',
          text: [
            'El recuadro de arriba en la página de inicio muestra el Tenant ID de 6 dígitos de tu organización. Haz clic en "Copy" para copiarlo.',
            'Quienes crean cursos lo escriben para conectar la app de escritorio de Soteria Forge con tu organización. No es una contraseña: igual inician sesión con su propia cuenta. Los números de ticket de soporte también empiezan con él.',
          ],
        },
        {
          title: '4. Funciona en un iPhone Duo doblado',
          text: [
            'Todas las páginas funcionan en el teléfono. Doblado, las tablas se desplazan de lado dentro de su recuadro; abierto, ves el diseño completo.',
          ],
          shot: 'home-duo-folded.png',
          alt: 'La página de inicio en un iPhone Duo doblado',
        },
      ],
      tips: [
        '¿Eres nuevo? La primera vez que abres Home, un recorrido corto te muestra las áreas principales. Repítelo cuando quieras con "Take the tour" al final de la página.',
        'Los instructores usan la misma app pero ven menos áreas; el menú solo muestra lo que tu rol puede abrir.',
      ],
    },
  },

  // ───────────────────────── People
  {
    slug: 'invite-members',
    category: 'people',
    route: '/members',
    keywords: ['invite', 'email', 'role', 'invitar', 'rol', 'correo'],
    en: {
      title: 'Invite people by email',
      summary:
        'Add admins, instructors and learners who have an email address, and pick their role.',
      steps: [
        {
          title: '1. Open Members',
          text: [
            'Click Members in the menu. The page lists everyone in your organization with their sign-in, role and status.',
          ],
          shot: 'members.png',
          alt: 'The Members page with the Invite Member form, the Add Field Worker form and the members table',
        },
        {
          title: '2. Fill in Invite Member',
          text: [
            'Type the person’s Email address and, if you like, a Display name.',
            'Pick a role: learner (takes training), instructor (builds content, runs classes, records evaluations) or tenant_admin (everything in this app, including other people’s roles).',
            'Pick the email language: Organization default (set on Branding), English or Español. Then click Invite.',
          ],
        },
        {
          title: '3. The invite is emailed for you',
          text: [
            'Forge emails the invite on its own and the note under the form says so: there is nothing else to do. To send it yourself too (for example by text message), open "Send the link yourself instead" and copy the link.',
            'The person opens the link, chooses a password (at least 8 characters) and is signed in. Until then their status shows invited.',
          ],
        },
        {
          title: '4. Check the invite email, or send it again',
          text: [
            'Under an invited person’s status you see what happened to the email: Invite email sent, queued (it goes out within minutes), failed, or blocked (the address bounced before).',
            'Click Resend invite to make a fresh link and email it again (the old link stops working). The new link also appears at the top to copy. Under the status you can change which language that person’s emails use.',
          ],
          shot: 'members-resend.png',
          alt: 'An invited person with “Invite email sent”, the email language menu and the Resend invite button',
        },
      ],
      tips: [
        'Invite links last 7 days. If one runs out, the person clicks "Forgot password?" on the sign-in page and types their email: they get a fresh invite link (this needs the server’s email to be working).',
        'Admins must set up two-step sign-in the first time they sign in. Learners and instructors can turn it on themselves.',
      ],
    },
    es: {
      title: 'Invita personas por correo',
      summary: 'Agrega administradores, instructores y alumnos que tienen correo, y elige su rol.',
      steps: [
        {
          title: '1. Abre Members',
          text: [
            'Haz clic en "Members" en el menú. La página muestra a todos en tu organización con su forma de entrar, su rol y su estado.',
          ],
          shot: 'members.png',
          alt: 'La página Members con el formulario Invite Member, el formulario Add Field Worker y la tabla de miembros',
        },
        {
          title: '2. Llena "Invite Member"',
          text: [
            'Escribe el correo ("Email address") y, si quieres, un nombre ("Display name").',
            'Elige un rol: learner (toma la formación), instructor (crea contenido, da clases, registra evaluaciones) o tenant_admin (todo en esta app, incluso los roles de otros).',
            'Elige el idioma del correo: "Organization default" (el de Branding), "English" o "Español". Luego haz clic en "Invite".',
          ],
        },
        {
          title: '3. La invitación se envía por correo sola',
          text: [
            'Forge envía la invitación por correo solo y la nota debajo del formulario lo confirma: no tienes que hacer nada más. Para enviarla tú también (por ejemplo por mensaje de texto), abre "Send the link yourself instead" y copia el enlace.',
            'La persona abre el enlace, elige una contraseña (mínimo 8 caracteres) y queda dentro. Mientras tanto su estado dice invited.',
          ],
        },
        {
          title: '4. Revisa el correo de invitación o envíalo otra vez',
          text: [
            'Debajo del estado de una persona invitada ves qué pasó con el correo: "Invite email sent" (enviado), "queued" (sale en unos minutos), "failed" (falló) o "blocked" (esa dirección rebotó antes).',
            'Haz clic en "Resend invite" para crear un enlace nuevo y volver a enviarlo (el anterior deja de funcionar). El enlace nuevo también aparece arriba para copiarlo. Debajo del estado puedes cambiar el idioma de los correos de esa persona.',
          ],
          shot: 'members-resend.png',
          alt: 'Una persona invitada con “Invite email sent”, el menú de idioma del correo y el botón Resend invite',
        },
      ],
      tips: [
        'Los enlaces de invitación duran 7 días. Si uno vence, la persona hace clic en "Forgot password?" en la página de inicio de sesión y escribe su correo: le llega un enlace nuevo (necesita que el correo del servidor funcione).',
        'Los administradores deben configurar el inicio de sesión en dos pasos la primera vez que entran. Alumnos e instructores pueden activarlo ellos mismos.',
      ],
    },
  },
  {
    slug: 'field-workers-pins',
    category: 'people',
    route: '/members',
    keywords: ['pin', 'username', 'shared device', 'no email', 'usuario', 'sin correo', 'ipad'],
    en: {
      title: 'Add field workers who have no email (username and PIN)',
      summary:
        'Give people without a company email a username and 6-digit PIN for shared iPads and break-room kiosks.',
      steps: [
        {
          title: '1. Fill in Add Field Worker',
          text: [
            'On Members, find Add Field Worker. Type the worker’s Full name.',
            'Username and 6-digit PIN are optional: leave them blank and Forge makes them up. Add an email only if they have one.',
            'Click Add worker.',
          ],
          shot: 'members-pin.png',
          alt: 'The Add Field Worker form and the box showing the new username and PIN',
        },
        {
          title: '2. Hand over the sign-in details now',
          text: [
            'A box shows the username, the PIN and the address to sign in at. Write them down or hand them over now: the PIN is not shown again.',
            'The worker signs in on the learner portal’s Username & PIN tab.',
            'Click Done to close the box.',
          ],
        },
        {
          title: '3. Reset or turn off a PIN later',
          text: [
            'In the members table, the worker’s Sign-in column shows their username and "PIN". After too many wrong tries it shows PIN locked.',
            'Click Reset PIN in the Actions column: a new PIN is shown once. Learners who have no PIN yet get a Give PIN button instead. Turn off PIN appears for people who also have an email, so they go back to signing in with their password.',
          ],
        },
      ],
      tips: [
        'Training notices for people without email go to their supervisor. Set supervisors in Training matrix, Employees.',
      ],
    },
    es: {
      title: 'Agrega trabajadores de campo sin correo (usuario y PIN)',
      summary:
        'Da a quienes no tienen correo de la empresa un usuario y un PIN de 6 dígitos para iPads compartidos y quioscos.',
      steps: [
        {
          title: '1. Llena "Add Field Worker"',
          text: [
            'En Members, busca "Add Field Worker". Escribe el nombre completo ("Full name").',
            'El usuario y el PIN de 6 dígitos son opcionales: déjalos en blanco y Forge los crea. Agrega correo solo si lo tiene.',
            'Haz clic en "Add worker".',
          ],
          shot: 'members-pin.png',
          alt: 'El formulario Add Field Worker y el recuadro con el usuario y PIN nuevos',
        },
        {
          title: '2. Entrega los datos de acceso ahora',
          text: [
            'Un recuadro muestra el usuario, el PIN y la dirección donde entrar. Anótalos o entrégalos ya: el PIN no se vuelve a mostrar.',
            'El trabajador entra en la pestaña "Username & PIN" del portal del alumno.',
            'Haz clic en "Done" para cerrar el recuadro.',
          ],
        },
        {
          title: '3. Restablece o apaga un PIN después',
          text: [
            'En la tabla, la columna "Sign-in" muestra su usuario y "PIN". Tras demasiados intentos fallidos dice "PIN locked".',
            'Haz clic en "Reset PIN" en la columna "Actions": el nuevo PIN se muestra una vez. Los alumnos que aún no tienen PIN tienen el botón "Give PIN". "Turn off PIN" aparece para quienes también tienen correo, para que vuelvan a entrar con su contraseña.',
          ],
        },
      ],
      tips: [
        'Los avisos de formación de quienes no tienen correo van a su supervisor. Asigna supervisores en Training matrix, Employees.',
      ],
    },
  },
  {
    slug: 'change-role-deactivate',
    category: 'people',
    route: '/members',
    keywords: ['deactivate', 'role', 'export', 'leaver', 'desactivar', 'exportar'],
    en: {
      title: 'Change a role, deactivate someone or export their data',
      summary:
        'Promote or demote people, block a leaver from signing in, and download a person’s records.',
      steps: [
        {
          title: '1. Change a role',
          text: [
            'On Members, use the drop-down in the person’s Role column. The change saves straight away and applies on their next click.',
          ],
          shot: 'members-actions.png',
          alt: 'A row of the members table with the role drop-down and the Deactivate and Export data buttons',
        },
        {
          title: '2. Deactivate a leaver',
          text: [
            'Click Deactivate in the Actions column. They can no longer sign in, but their training history stays for your records and reports.',
            'Changed your mind? Click Reactivate.',
          ],
        },
        {
          title: '3. Export someone’s data',
          text: [
            'Click Export data to download everything Forge holds about that person as a file. Use it for a records request from the employee.',
          ],
        },
      ],
      tips: [
        'Every role change, deactivation and export is written to the Audit log.',
        'Deleting a person for good is a privacy request handled by Soteria Forge support. Open a ticket.',
      ],
    },
    es: {
      title: 'Cambia un rol, desactiva a alguien o exporta sus datos',
      summary:
        'Sube o baja de rol, bloquea a quien se va de la empresa y descarga los registros de una persona.',
      steps: [
        {
          title: '1. Cambia un rol',
          text: [
            'En Members, usa la lista de la columna "Role" de esa persona. El cambio se guarda al instante y aplica en su siguiente clic.',
          ],
          shot: 'members-actions.png',
          alt: 'Una fila de la tabla con la lista de roles y los botones Deactivate y Export data',
        },
        {
          title: '2. Desactiva a quien se va',
          text: [
            'Haz clic en "Deactivate" en la columna "Actions". Ya no puede entrar, pero su historial se queda para tus registros e informes.',
            '¿Cambiaste de opinión? Haz clic en "Reactivate".',
          ],
        },
        {
          title: '3. Exporta los datos de alguien',
          text: [
            'Haz clic en "Export data" para descargar en un archivo todo lo que Forge guarda de esa persona. Úsalo cuando un empleado pida sus registros.',
          ],
        },
      ],
      tips: [
        'Cada cambio de rol, desactivación y exportación queda en el "Audit log".',
        'Borrar a una persona para siempre es una solicitud de privacidad que atiende el soporte de Soteria Forge. Abre un ticket.',
      ],
    },
  },

  // ───────────────────────── Courses and content
  {
    slug: 'build-a-course',
    category: 'content',
    route: '/courses',
    keywords: ['course', 'module', 'lesson', 'publish', 'curso', 'módulo', 'lección', 'publicar'],
    en: {
      title: 'Build a course: modules, lessons and publishing',
      summary:
        'Create a course, organize it into modules, add lessons of any type and publish it for learners.',
      steps: [
        {
          title: '1. Create the course',
          text: [
            'Click Courses in the menu. Under New Course, type a Course title and an optional description, then click Create Course.',
            'The course starts as a draft: learners can’t see it yet.',
          ],
          shot: 'courses.png',
          alt: 'The Courses page with the New Course form and the list of courses with their status',
        },
        {
          title: '2. Add modules',
          text: [
            'Click Edit on the course. Under Add Module, type a Module title (and an optional label such as "Week 1"), then click Add Module.',
            'Use the arrows to move modules up or down.',
          ],
          shot: 'course-editor.png',
          alt: 'The course editor with Offline access, Certificate validity, Add Module and the list of modules and lessons',
        },
        {
          title: '3. Add lessons',
          text: [
            'Click Add lesson inside a module. Give it a title and pick a Content type: slides (build it in Forge), video, quiz, game, unity (simulator), scorm or cmi5.',
            'Fill in what that type needs (for example the quiz to use, or a video link), the estimated minutes and the XP reward, then save.',
            'For a slides lesson, click ✏️ Build slides next to it to open the slide builder.',
          ],
        },
        {
          title: '4. Publish',
          text: [
            'Back on Courses, click Publish. Now you can assign it, require it in the training matrix and learners can find it. Unpublish hides it again without deleting anything.',
          ],
        },
      ],
      tips: [
        'The total estimated time at the bottom of the course editor adds up every lesson’s minutes.',
        'Courses shared to you by Soteria Forge arrive as drafts. Look them over, then publish.',
      ],
    },
    es: {
      title: 'Crea un curso: módulos, lecciones y publicación',
      summary:
        'Crea un curso, organízalo en módulos, agrega lecciones de cualquier tipo y publícalo para los alumnos.',
      steps: [
        {
          title: '1. Crea el curso',
          text: [
            'Haz clic en "Courses" en el menú. En "New Course", escribe el título ("Course title") y una descripción opcional, y haz clic en "Create Course".',
            'El curso empieza como borrador (draft): los alumnos todavía no lo ven.',
          ],
          shot: 'courses.png',
          alt: 'La página Courses con el formulario New Course y la lista de cursos con su estado',
        },
        {
          title: '2. Agrega módulos',
          text: [
            'Haz clic en "Edit" en el curso. En "Add Module", escribe el título del módulo (y una etiqueta opcional como "Semana 1") y haz clic en "Add Module".',
            'Usa las flechas para subir o bajar módulos.',
          ],
          shot: 'course-editor.png',
          alt: 'El editor del curso con Offline access, Certificate validity, Add Module y la lista de módulos y lecciones',
        },
        {
          title: '3. Agrega lecciones',
          text: [
            'Haz clic en "Add lesson" dentro de un módulo. Ponle título y elige el tipo ("Content type"): slides (se crea en Forge), video, quiz, game, unity (simulador), scorm o cmi5.',
            'Llena lo que pide ese tipo (por ejemplo, el examen a usar o el enlace del video), los minutos estimados y la XP, y guarda.',
            'En una lección slides, haz clic en "✏️ Build slides" para abrir el creador de diapositivas.',
          ],
        },
        {
          title: '4. Publica',
          text: [
            'De vuelta en Courses, haz clic en "Publish". Ya puedes asignarlo, hacerlo obligatorio en la matriz y los alumnos lo encuentran. "Unpublish" lo oculta sin borrar nada.',
          ],
        },
      ],
      tips: [
        'El tiempo total estimado al final del editor suma los minutos de cada lección.',
        'Los cursos que Soteria Forge comparte contigo llegan como borradores. Revísalos y publícalos.',
      ],
    },
  },
  {
    slug: 'slide-builder',
    category: 'content',
    route: '/courses',
    keywords: ['slides', 'narration', 'voice', 'video upload', 'diapositivas', 'narración', 'voz'],
    en: {
      title: 'Build a slide lesson with pictures, video, questions and narration',
      summary:
        'Use the slide builder to make a lesson in Forge itself, with a voice that reads each slide.',
      steps: [
        {
          title: '1. Open the slide builder',
          text: [
            'In the course editor, add a lesson with Content type slides, save it, then click ✏️ Build slides next to it.',
            'The slide list is on the left, the slide you are editing in the middle, and the tools (＋ Add, 🎨 Look, 🎙 Voice) on the right. On a phone they stack.',
          ],
          shot: 'slide-builder.png',
          alt: 'The slide builder with the slide list, the slide being edited and the Add tools',
        },
        {
          title: '2. Add things to a slide',
          text: [
            'Click ＋ Add and pick a block: text, points, a picture, a Vimeo video, a question, a game and more. Click anything on the slide to change it.',
            'To play your own short clip, use Video from your computer (MP4 works best). It plays in place of the slide’s picture.',
          ],
        },
        {
          title: '3. Choose the look and the voice',
          text: [
            '🎨 Look sets the layout, the transition and the background. 🎙 Voice is where you type what the narrator says and pick the voice. The voice is recorded when you publish.',
          ],
        },
        {
          title: '4. Preview and publish',
          text: [
            'Click 👁 Preview to see it as a learner. Changes save on their own; ↶ Undo and ↷ Redo are at the top.',
            'Click Publish. If something needs fixing first, the list tells you what and the Fix button takes you there. Then click Publish to my learners.',
          ],
        },
      ],
      tips: [
        'If someone else saves the same lesson while you work, a banner offers to load their version so nothing is overwritten.',
        'Hide a slide from learners without deleting it with 🙈 Hide from learners.',
      ],
    },
    es: {
      title: 'Crea una lección de diapositivas con fotos, video, preguntas y narración',
      summary:
        'Usa el creador de diapositivas para hacer una lección dentro de Forge, con una voz que lee cada diapositiva.',
      steps: [
        {
          title: '1. Abre el creador de diapositivas',
          text: [
            'En el editor del curso, agrega una lección de tipo slides, guárdala y haz clic en "✏️ Build slides" junto a ella.',
            'La lista de diapositivas está a la izquierda, la que editas en el centro y las herramientas ("＋ Add", "🎨 Look", "🎙 Voice") a la derecha. En el teléfono se apilan.',
          ],
          shot: 'slide-builder.png',
          alt: 'El creador de diapositivas con la lista, la diapositiva en edición y las herramientas',
        },
        {
          title: '2. Agrega cosas a una diapositiva',
          text: [
            'Haz clic en "＋ Add" y elige un bloque: texto, puntos, foto, video de Vimeo, pregunta, juego y más. Haz clic en cualquier cosa de la diapositiva para cambiarla.',
            'Para tu propio clip corto, usa "Video from your computer" (mejor en MP4). Se reproduce en lugar de la foto de la diapositiva.',
          ],
        },
        {
          title: '3. Elige el aspecto y la voz',
          text: [
            '"🎨 Look" define el diseño, la transición y el fondo. En "🎙 Voice" escribes lo que dice el narrador y eliges la voz. La voz se graba al publicar.',
          ],
        },
        {
          title: '4. Revisa y publica',
          text: [
            'Haz clic en "👁 Preview" para verla como alumno. Los cambios se guardan solos; "↶ Undo" y "↷ Redo" están arriba.',
            'Haz clic en "Publish". Si algo falta, la lista te dice qué y el botón "Fix" te lleva ahí. Luego haz clic en "Publish to my learners".',
          ],
        },
      ],
      tips: [
        'Si alguien más guarda la misma lección mientras trabajas, un aviso te ofrece cargar su versión para no sobrescribir nada.',
        'Oculta una diapositiva sin borrarla con "🙈 Hide from learners".',
      ],
    },
  },
  {
    slug: 'quizzes',
    category: 'content',
    route: '/quizzes',
    keywords: ['quiz', 'test', 'pass mark', 'question', 'examen', 'pregunta', 'aprobar'],
    en: {
      title: 'Make a quiz and set the pass mark',
      summary:
        'Create a graded quiz, add questions and answers, set the pass percentage and attempts, then use it in a course.',
      steps: [
        {
          title: '1. Create the quiz',
          text: [
            'Click Quizzes in the menu. Type a Quiz title and a pass threshold %, then click Create Quiz. Click Edit to open it.',
          ],
          shot: 'quizzes.png',
          alt: 'The Quizzes page with the New Quiz form and the list of quizzes',
        },
        {
          title: '2. Settings',
          text: [
            'Under Settings, set the Pass threshold (%) and Max attempts (leave blank for unlimited). Click Save Settings.',
          ],
          shot: 'quiz-editor.png',
          alt: 'The quiz editor with Settings, Add Question and the questions list',
        },
        {
          title: '3. Add questions',
          text: [
            'Under Add Question, pick the Question type, type the prompt and the points, and click Add Question.',
            'For each question, add Options and tick Correct on the right one (or ones). Click Save Quiz when you are done.',
          ],
        },
        {
          title: '4. Put it in a course',
          text: ['In the course editor, add a lesson with Content type quiz and pick this quiz.'],
        },
      ],
      tips: [
        'Quizzes are graded on the server, so learners can’t see the answers in their browser.',
        'Never upload a quiz’s answer key to the AI Knowledge Base.',
      ],
    },
    es: {
      title: 'Crea un examen y define la calificación para aprobar',
      summary:
        'Crea un examen calificado, agrega preguntas y respuestas, define el porcentaje y los intentos, y úsalo en un curso.',
      steps: [
        {
          title: '1. Crea el examen',
          text: [
            'Haz clic en "Quizzes" en el menú. Escribe el título y el porcentaje para aprobar y haz clic en "Create Quiz". Haz clic en "Edit" para abrirlo.',
          ],
          shot: 'quizzes.png',
          alt: 'La página Quizzes con el formulario New Quiz y la lista de exámenes',
        },
        {
          title: '2. Configuración',
          text: [
            'En "Settings", define "Pass threshold (%)" y "Max attempts" (en blanco es ilimitado). Haz clic en "Save Settings".',
          ],
          shot: 'quiz-editor.png',
          alt: 'El editor de examen con Settings, Add Question y la lista de preguntas',
        },
        {
          title: '3. Agrega preguntas',
          text: [
            'En "Add Question", elige el tipo, escribe la pregunta y los puntos, y haz clic en "Add Question".',
            'En cada pregunta agrega opciones ("Options") y marca "Correct" en la correcta (o las correctas). Haz clic en "Save Quiz" al terminar.',
          ],
        },
        {
          title: '4. Ponlo en un curso',
          text: ['En el editor del curso, agrega una lección de tipo quiz y elige este examen.'],
        },
      ],
      tips: [
        'Los exámenes se califican en el servidor, así que los alumnos no pueden ver las respuestas en su navegador.',
        'Nunca subas la clave de respuestas a la base de conocimiento de IA.',
      ],
    },
  },
  {
    slug: 'games',
    category: 'content',
    route: '/games',
    keywords: ['game', 'flip', 'match', 'sort', 'scenario', 'juego', 'emparejar'],
    en: {
      title: 'Make a no-code card game',
      summary:
        'Build Flip & Reveal, Match Pairs, Sort Buckets or Scenario Cards games and add them to lessons.',
      steps: [
        {
          title: '1. Create the game',
          text: [
            'Click Games in the menu. Type a Game title, pick a Template type (Flip & Reveal, Match Pairs, Sort Buckets or Scenario Cards) and click Create Game.',
          ],
          shot: 'games.png',
          alt: 'The Games page with the New Game form and the list of games',
        },
        {
          title: '2. Fill in the cards',
          text: [
            'Click Edit. Each template has its own form: cards and reveal text, question and answer pairs, cards and the buckets they belong in, or scenarios with choices (tick Correct on the right ones).',
            'Click Save Game. If something is missing, the page lists what to fix first.',
          ],
        },
        {
          title: '3. Use it in a course',
          text: [
            'In the course editor, add a lesson with Content type game and pick it, or add it to a slide with ＋ Add.',
          ],
        },
      ],
      tips: [
        'Point-and-click inspections (like the forklift inspection) are set up when their course is loaded and have no editor here yet.',
      ],
    },
    es: {
      title: 'Crea un juego de tarjetas sin programar',
      summary:
        'Crea juegos Flip & Reveal, Match Pairs, Sort Buckets o Scenario Cards y agrégalos a lecciones.',
      steps: [
        {
          title: '1. Crea el juego',
          text: [
            'Haz clic en "Games" en el menú. Escribe el título, elige la plantilla ("Template type": Flip & Reveal, Match Pairs, Sort Buckets o Scenario Cards) y haz clic en "Create Game".',
          ],
          shot: 'games.png',
          alt: 'La página Games con el formulario New Game y la lista de juegos',
        },
        {
          title: '2. Llena las tarjetas',
          text: [
            'Haz clic en "Edit". Cada plantilla tiene su formulario: tarjetas y texto que se revela, pares de pregunta y respuesta, tarjetas y las cubetas donde van, o escenarios con opciones (marca "Correct" en las correctas).',
            'Haz clic en "Save Game". Si falta algo, la página te dice qué corregir.',
          ],
        },
        {
          title: '3. Úsalo en un curso',
          text: [
            'En el editor del curso, agrega una lección de tipo game y elígelo, o agrégalo a una diapositiva con "＋ Add".',
          ],
        },
      ],
      tips: [
        'Las inspecciones de apuntar y hacer clic (como la del montacargas) se configuran al cargar su curso y aún no tienen editor aquí.',
      ],
    },
  },
  {
    slug: 'offline-and-certificate-validity',
    category: 'content',
    route: '/courses',
    keywords: [
      'offline',
      'certificate',
      'expiry',
      'renewal',
      'sin internet',
      'certificado',
      'vencimiento',
    ],
    en: {
      title: 'Allow offline use and set how long certificates last',
      summary:
        'Let learners download a course for places without Wi-Fi, and make certificates expire so renewals are tracked.',
      steps: [
        {
          title: '1. Turn on offline access',
          text: [
            'Open the course (Courses, Edit). Under Offline access, tick Available offline. Learners can then download uploaded videos, pictures and narration on their device.',
            'YouTube and Vimeo lessons still need a connection. The Offline column on Courses shows how many lessons can play offline.',
          ],
          shot: 'course-editor.png',
          alt: 'The course editor showing the Offline access and Certificate validity settings',
        },
        {
          title: '2. Set certificate validity',
          text: [
            'Under Certificate validity, type how many months certificates stay current, for example 36 for forklift operation. Leave it blank if they never expire.',
            'Learners and admins get reminders 90, 60 and 30 days before a certificate expires. Expiring certificates also show in the Compliance & competency report.',
          ],
        },
      ],
      tips: [
        'Every certificate has a code and a QR code. Anyone can scan it, or type the code at soteriaforge.online/verify, to check it is real and in date.',
      ],
    },
    es: {
      title: 'Permite el uso sin internet y define cuánto duran los certificados',
      summary:
        'Deja que los alumnos descarguen un curso para lugares sin Wi-Fi y haz que los certificados venzan para controlar las renovaciones.',
      steps: [
        {
          title: '1. Activa el acceso sin internet',
          text: [
            'Abre el curso (Courses, Edit). En "Offline access", marca "Available offline". Los alumnos podrán descargar en su dispositivo los videos, fotos y narración subidos.',
            'Las lecciones de YouTube y Vimeo siguen necesitando conexión. La columna "Offline" en Courses muestra cuántas lecciones se pueden ver sin internet.',
          ],
          shot: 'course-editor.png',
          alt: 'El editor del curso con las opciones Offline access y Certificate validity',
        },
        {
          title: '2. Define la vigencia del certificado',
          text: [
            'En "Certificate validity", escribe cuántos meses dura vigente el certificado, por ejemplo 36 para montacargas. Déjalo en blanco si nunca vence.',
            'Alumnos y administradores reciben recordatorios 90, 60 y 30 días antes del vencimiento. Los certificados por vencer también salen en el informe "Compliance & competency".',
          ],
        },
      ],
      tips: [
        'Cada certificado tiene un código y un código QR. Cualquiera puede escanearlo, o escribir el código en soteriaforge.online/verify, para comprobar que es real y vigente.',
      ],
    },
  },
  {
    slug: 'course-versions',
    category: 'content',
    route: '/courses',
    keywords: [
      'version',
      'changelog',
      "what's changed",
      'retraining',
      'retrain',
      'versión',
      'cambios',
      'reentrenamiento',
    ],
    en: {
      title: 'See what changed in a course and send learners back for retraining',
      summary:
        'Courses loaded from Forge’s library have a version and a changelog. See who finished which version, and reopen the course for people trained on an older one after a safety change.',
      steps: [
        {
          title: '1. Open the Versions panel',
          text: [
            'Open the course (Courses, Edit) and scroll to the bottom. Courses from Forge’s library (Forklift, Forge Manufacturing, HazCom and the library lessons) have a Versions panel. Courses you built yourself don’t.',
            'What’s changed lists every version, newest first. Major means a safety step or the test changed. Minor means new or reworded material. Patch means typo or layout fixes. A version below 1.0 is a draft waiting for trainer sign-off.',
          ],
          shot: 'course-versions.png',
          alt: 'The Versions panel: current version, what changed, finishes by version and the retraining list',
        },
        {
          title: '2. Check who finished which version',
          text: [
            'Finished, by version shows how many learners finished each version. "Before versions were recorded" counts people who finished before Forge kept track.',
            'Each certificate also says which version the learner took, and so does the certificate check page.',
          ],
        },
        {
          title: '3. Reopen the course for retraining',
          text: [
            'After a major change, the people who finished an older major version are listed under Retraining. Tick who should retake it, or Select all.',
            'Pick a Due date (30 days ahead unless you change it) and press Reopen. Their earlier certificate and records stay as they were, and the course shows up again on their home page with the due date.',
          ],
        },
      ],
      tips: [
        'Learners see the version on the course page, with a What’s new list. Someone who finished an older version sees what changed since then.',
        'Nobody is listed for retraining on a draft (0.x) course or after a minor or patch change.',
      ],
    },
    es: {
      title: 'Mira qué cambió en un curso y envía a los alumnos a reentrenamiento',
      summary:
        'Los cursos de la biblioteca de Forge tienen una versión y una lista de cambios. Mira quién terminó cada versión y reabre el curso para quienes se formaron con una anterior después de un cambio de seguridad.',
      steps: [
        {
          title: '1. Abre el panel de versiones',
          text: [
            'Abre el curso (Courses, Edit) y baja hasta el final. Los cursos de la biblioteca de Forge (Montacargas, Forge Manufacturing, HazCom y las lecciones de la biblioteca) tienen el panel "Versiones". Los cursos que creaste tú no lo tienen.',
            'La lista de cambios muestra cada versión, la más nueva primero. "Major" significa que cambió un paso de seguridad o la prueba. "Minor" significa material nuevo o redactado de otra forma. "Patch" significa correcciones de ortografía o diseño. Una versión menor que 1.0 es un borrador que espera la aprobación del instructor.',
          ],
          shot: 'course-versions.png',
          alt: 'El panel de versiones: versión actual, cambios, terminados por versión y la lista de reentrenamiento',
        },
        {
          title: '2. Revisa quién terminó cada versión',
          text: [
            'La sección de terminados por versión muestra cuántos alumnos terminaron cada versión. "Antes de que se registraran versiones" cuenta a quienes terminaron antes de que Forge las registrara.',
            'Cada certificado también dice qué versión tomó el alumno, igual que la página de verificación del certificado.',
          ],
        },
        {
          title: '3. Reabre el curso para reentrenamiento',
          text: [
            'Después de un cambio mayor, quienes terminaron una versión mayor anterior aparecen en la lista de reentrenamiento. Marca quién debe volver a tomarlo, o "Seleccionar todos".',
            'Elige la fecha límite (30 días después, salvo que la cambies) y pulsa "Reabrir". Su certificado y registros anteriores se conservan, y el curso vuelve a aparecer en su página de inicio con la fecha límite.',
          ],
        },
      ],
      tips: [
        'Los alumnos ven la versión en la página del curso, con una lista de novedades. Quien terminó una versión anterior ve qué cambió desde entonces.',
        'Nadie aparece para reentrenamiento en un curso borrador (0.x) ni después de un cambio menor o de corrección.',
      ],
    },
  },
  {
    slug: 'site-profile',
    category: 'content',
    route: '/site-profile',
    keywords: ['site', 'plant', 'muster point', 'manufacturing', 'planta', 'punto de reunión'],
    en: {
      title: 'Put your own plant’s facts into lessons (site profile)',
      summary:
        'Fill in your muster point, emergency number and other site facts so courses like Forge Manufacturing show them.',
      steps: [
        {
          title: '1. Open Site profile',
          text: [
            'Click Site profile in the menu. Each box is one fact that lessons can show, such as your emergency number or where to find safety data sheets.',
          ],
          shot: 'site-profile.png',
          alt: 'The Site profile page with a box for each site fact and the generic wording under each',
        },
        {
          title: '2. Fill in what applies and save',
          text: [
            'Type your own wording. Leave a box blank to keep the generic wording shown under it. Click Save.',
            'Learners see your wording inside the lessons the next time they open them.',
          ],
        },
      ],
    },
    es: {
      title: 'Pon los datos de tu planta en las lecciones (perfil del sitio)',
      summary:
        'Llena tu punto de reunión, número de emergencia y otros datos para que cursos como Forge Manufacturing los muestren.',
      steps: [
        {
          title: '1. Abre "Site profile"',
          text: [
            'Haz clic en "Site profile" en el menú. Cada recuadro es un dato que las lecciones pueden mostrar, como tu número de emergencia o dónde están las hojas de datos de seguridad.',
          ],
          shot: 'site-profile.png',
          alt: 'La página Site profile con un recuadro para cada dato y el texto genérico debajo',
        },
        {
          title: '2. Llena lo que aplique y guarda',
          text: [
            'Escribe tu propio texto. Deja en blanco un recuadro para mantener el texto genérico que aparece debajo. Haz clic en "Save".',
            'Los alumnos ven tu texto en las lecciones la próxima vez que las abran.',
          ],
        },
      ],
    },
  },

  // ───────────────────────── Assigning training
  {
    slug: 'assign-a-course',
    category: 'assign',
    route: '/courses',
    keywords: ['assign', 'due date', 'enroll', 'asignar', 'fecha límite', 'inscribir'],
    en: {
      title: 'Assign a course to people with a due date',
      summary: 'Give a published course to chosen learners, with or without a deadline.',
      steps: [
        {
          title: '1. Open the course',
          text: ['On Courses, make sure the course is published, then click Edit.'],
        },
        {
          title: '2. Pick learners and a due date',
          text: [
            'Scroll to Assign to Learners. Choose people in Select learners, set a Due date if there is one, and click Assign.',
            'The page shows how many were assigned and how many were skipped (people who already have it).',
          ],
          shot: 'course-assign.png',
          alt: 'The Assign to Learners section of the course editor with the learner picker and due date',
        },
      ],
      tips: [
        'For training that every person in a job must take, use the Training matrix instead: new hires get it automatically.',
      ],
    },
    es: {
      title: 'Asigna un curso a personas con fecha límite',
      summary: 'Da un curso publicado a los alumnos que elijas, con o sin fecha límite.',
      steps: [
        {
          title: '1. Abre el curso',
          text: ['En Courses, confirma que el curso esté publicado y haz clic en "Edit".'],
        },
        {
          title: '2. Elige alumnos y fecha límite',
          text: [
            'Baja a "Assign to Learners". Elige personas en "Select learners", pon una fecha límite ("Due date") si la hay y haz clic en "Assign".',
            'La página muestra cuántos se asignaron y cuántos se omitieron (quienes ya lo tenían).',
          ],
          shot: 'course-assign.png',
          alt: 'La sección Assign to Learners del editor con el selector de alumnos y la fecha límite',
        },
      ],
      tips: [
        'Para la formación que toda persona de un puesto debe tomar, usa la matriz de formación: los nuevos la reciben automáticamente.',
      ],
    },
  },
  {
    slug: 'training-matrix',
    category: 'assign',
    route: '/training-matrix',
    keywords: [
      'matrix',
      'position',
      'onboarding',
      'refresher',
      'supervisor',
      'reminder',
      'matriz',
      'puesto',
      'recordatorio',
    ],
    en: {
      title: 'Require training by position with the training matrix',
      summary:
        'Tick which courses each job needs. Everyone in that job gets them, new hires included, with reminders and refreshers.',
      steps: [
        {
          title: '1. Add positions and tick courses (Matrix tab)',
          text: [
            'Click Training matrix. Type a New position name (for example Forklift Operator) and click Add position.',
            'Tick a box to make a course required for that position. Everyone in the position gets it right away. Only published courses appear.',
          ],
          shot: 'matrix.png',
          alt: 'The Matrix tab with positions down the side, courses across the top and ticked boxes',
        },
        {
          title: '2. Set onboarding, due dates and refreshers',
          text: [
            'Click a ticked box to open its settings: Onboarding course, Unlocks days after the employee starts the position, Due within days of unlocking and Refresher every months.',
            'Not required removes it. Anyone who hasn’t started the course loses it; started or finished courses are kept.',
          ],
        },
        {
          title: '3. Give people their positions (Employees tab)',
          text: [
            'Open Employees and click Edit on a person. Set their Supervisor, Hire date and where Training notices go, add a position with its Start date, then click Save and load training.',
            'Their required courses load at once. A future start date schedules them.',
          ],
          shot: 'matrix-employee.png',
          alt: 'The Employees tab with one employee open: supervisor, hire date, positions and required training',
        },
        {
          title: '4. See who is behind and print supervisor lists',
          text: [
            'Who is behind shows every employee against every required course; filter by position. Start retake gives someone a fresh attempt.',
            'Supervisor print-outs: pick a supervisor and click Print for a list of their team’s due, overdue and upcoming training.',
          ],
          shot: 'matrix-behind.png',
          alt: 'The Who is behind tab showing employees and the status of each required course',
        },
        {
          title: '5. Reminders tab',
          text: [
            'Choose whether employees are emailed their reminders, when the supervisor is copied, how many days before the due date to remind (comma separated) and whether admins get a Monday digest of overdue training. Click Save settings.',
          ],
        },
      ],
      tips: [
        'People without a company email always have their notices sent to their supervisor.',
        'Supervisors can print their own list from "My team" in the learner portal.',
      ],
    },
    es: {
      title: 'Exige formación por puesto con la matriz de formación',
      summary:
        'Marca qué cursos necesita cada puesto. Todos en ese puesto los reciben, incluso los nuevos, con recordatorios y repasos.',
      steps: [
        {
          title: '1. Agrega puestos y marca cursos (pestaña Matrix)',
          text: [
            'Haz clic en "Training matrix". Escribe el nombre del puesto (por ejemplo Operador de montacargas) y haz clic en "Add position".',
            'Marca una casilla para que un curso sea obligatorio en ese puesto. Todos en el puesto lo reciben al instante. Solo aparecen los cursos publicados.',
          ],
          shot: 'matrix.png',
          alt: 'La pestaña Matrix con puestos a un lado, cursos arriba y casillas marcadas',
        },
        {
          title: '2. Define inducción, fechas límite y repasos',
          text: [
            'Haz clic en una casilla marcada para abrir su configuración: "Onboarding course", "Unlocks days after the employee starts the position", "Due within days of unlocking" y "Refresher every months".',
            '"Not required" lo quita. Quien no lo haya empezado lo pierde; los cursos empezados o terminados se conservan.',
          ],
        },
        {
          title: '3. Asigna puestos a las personas (pestaña Employees)',
          text: [
            'Abre "Employees" y haz clic en "Edit" en una persona. Define su supervisor, fecha de contratación y a dónde van los avisos, agrega un puesto con su fecha de inicio y haz clic en "Save and load training".',
            'Sus cursos obligatorios se cargan al momento. Una fecha de inicio futura los programa.',
          ],
          shot: 'matrix-employee.png',
          alt: 'La pestaña Employees con un empleado abierto: supervisor, fecha de contratación, puestos y formación obligatoria',
        },
        {
          title: '4. Mira quién va atrasado e imprime listas para supervisores',
          text: [
            '"Who is behind" muestra a cada empleado contra cada curso obligatorio; filtra por puesto. "Start retake" le da un intento nuevo a alguien.',
            '"Supervisor print-outs": elige un supervisor y haz clic en "Print" para una lista de la formación vencida, pendiente y próxima de su equipo.',
          ],
          shot: 'matrix-behind.png',
          alt: 'La pestaña Who is behind con los empleados y el estado de cada curso obligatorio',
        },
        {
          title: '5. Pestaña Reminders',
          text: [
            'Elige si los empleados reciben sus recordatorios por correo, cuándo se copia al supervisor, cuántos días antes de la fecha límite recordar (separados por comas) y si los administradores reciben un resumen los lunes. Haz clic en "Save settings".',
          ],
        },
      ],
      tips: [
        'Los avisos de quienes no tienen correo de la empresa siempre van a su supervisor.',
        'Los supervisores pueden imprimir su propia lista desde "My team" en el portal del alumno.',
      ],
    },
  },
  {
    slug: 'practical-evaluations',
    category: 'assign',
    route: '/practical',
    keywords: [
      'practical',
      'evaluation',
      'forklift',
      'osha',
      '1910.178',
      'evaluación práctica',
      'montacargas',
    ],
    en: {
      title: 'Record a practical forklift evaluation',
      summary:
        'Record the hands-on evaluation of an operator on a real truck, as 29 CFR 1910.178(l) requires.',
      steps: [
        {
          title: '1. Start a new evaluation',
          text: [
            'Click Practical in the menu, then New evaluation. Choose the Operator and Truck type, and fill in the truck make and model, site, training date and evaluation date.',
          ],
          shot: 'practical.png',
          alt: 'The Practical evaluations page with the list of recorded evaluations and the New evaluation button',
        },
        {
          title: '2. Mark each skill',
          text: [
            'Under Skills observed on the truck, mark each skill and add a note where it helps. The Overall line shows Pass or Needs practice as you go.',
          ],
        },
        {
          title: '3. Review and record',
          text: [
            'Click Review and record, check the summary, then Confirm and record.',
            'Records can’t be edited. To fix a mistake, click Record a correction on it: the new record supersedes the old one, which is kept unchanged.',
          ],
        },
      ],
      tips: [
        'Soteria Forge keeps the record; your organization certifies its operators.',
        'Practical results and next-due dates appear in the Compliance & competency report.',
      ],
    },
    es: {
      title: 'Registra una evaluación práctica de montacargas',
      summary:
        'Registra la evaluación práctica de un operador en un montacargas real, como lo pide 29 CFR 1910.178(l).',
      steps: [
        {
          title: '1. Empieza una evaluación nueva',
          text: [
            'Haz clic en "Practical" en el menú y luego en "New evaluation". Elige el operador y el tipo de montacargas, y llena marca y modelo, sitio, fecha de formación y fecha de evaluación.',
          ],
          shot: 'practical.png',
          alt: 'La página Practical evaluations con la lista de evaluaciones y el botón New evaluation',
        },
        {
          title: '2. Califica cada habilidad',
          text: [
            'En "Skills observed on the truck", califica cada habilidad y agrega una nota donde ayude. La línea "Overall" muestra Pass o Needs practice mientras avanzas.',
          ],
        },
        {
          title: '3. Revisa y registra',
          text: [
            'Haz clic en "Review and record", revisa el resumen y luego "Confirm and record".',
            'Los registros no se pueden editar. Para corregir un error, haz clic en "Record a correction": el registro nuevo reemplaza al anterior, que se conserva sin cambios.',
          ],
        },
      ],
      tips: [
        'Soteria Forge guarda el registro; tu organización certifica a sus operadores.',
        'Los resultados prácticos y las próximas fechas aparecen en el informe "Compliance & competency".',
      ],
    },
  },

  // ───────────────────────── Badges, crews and arcade
  {
    slug: 'cohorts-and-crews',
    category: 'engage',
    route: '/cohorts',
    keywords: ['cohort', 'crew', 'section', 'team', 'cohorte', 'cuadrilla', 'grupo'],
    en: {
      title: 'Organize learners into cohorts, sections and crews',
      summary: 'Group people for the crew board and for filtering analytics and reports.',
      steps: [
        {
          title: '1. Create a cohort',
          text: [
            'Click Cohorts. Type a Cohort name, set Starts and Ends if it has dates, and click Create Cohort. Click Open on it.',
          ],
          shot: 'cohorts.png',
          alt: 'The Cohorts & crews page with the New Cohort form and a list of cohorts',
        },
        {
          title: '2. Add sections and crews',
          text: [
            'Type a Section name and click Add Section. Inside a section, type a Crew name and click Add Crew.',
          ],
        },
        {
          title: '3. Put people in a crew',
          text: [
            'Tick the learners for the crew and click Save roster. Someone already in another crew is marked; saving moves them.',
          ],
        },
      ],
      tips: ['Analytics and the Compliance & competency report can be filtered by cohort.'],
    },
    es: {
      title: 'Organiza alumnos en cohortes, secciones y cuadrillas',
      summary: 'Agrupa personas para el tablero de cuadrillas y para filtrar análisis e informes.',
      steps: [
        {
          title: '1. Crea una cohorte',
          text: [
            'Haz clic en "Cohorts". Escribe el nombre, pon "Starts" y "Ends" si tiene fechas y haz clic en "Create Cohort". Haz clic en "Open".',
          ],
          shot: 'cohorts.png',
          alt: 'La página Cohorts & crews con el formulario New Cohort y la lista de cohortes',
        },
        {
          title: '2. Agrega secciones y cuadrillas',
          text: [
            'Escribe el nombre de la sección y haz clic en "Add Section". Dentro de una sección, escribe el nombre de la cuadrilla y haz clic en "Add Crew".',
          ],
        },
        {
          title: '3. Pon personas en una cuadrilla',
          text: [
            'Marca a los alumnos de la cuadrilla y haz clic en "Save roster". Si alguien ya está en otra cuadrilla se indica; al guardar se mueve.',
          ],
        },
      ],
      tips: ['Los análisis y el informe "Compliance & competency" se pueden filtrar por cohorte.'],
    },
  },
  {
    slug: 'badges',
    category: 'engage',
    route: '/badges',
    keywords: ['badge', 'credential', 'sign off', 'xp', 'insignia', 'credencial', 'aprobar'],
    en: {
      title: 'Create badges and sign off credentials',
      summary:
        'Make mission badges that learners earn on their own, and credentials an instructor signs off.',
      steps: [
        {
          title: '1. Create a badge',
          text: [
            'Click Badges. Fill in a Key (a short name with no spaces), Name, Description and Icon.',
            'Pick the Kind: Mission (earned automatically) or Credential (instructor sign-off). Pick the Rule (for example Lessons completed or Total XP) and the Target number, then click Create Badge.',
          ],
          shot: 'badges.png',
          alt: 'The Badges page with the badge form and the list of badges',
        },
        {
          title: '2. Sign off a credential',
          text: ['Click Sign off on a credential badge, choose the Learner and click Award.'],
        },
        {
          title: '3. Retire a badge',
          text: [
            'Retire hides a badge from learners and keeps everyone’s awards. Reactivate brings it back. Delete is only for badges nobody has earned.',
          ],
        },
      ],
    },
    es: {
      title: 'Crea insignias y aprueba credenciales',
      summary:
        'Crea insignias de misión que los alumnos ganan solos, y credenciales que aprueba un instructor.',
      steps: [
        {
          title: '1. Crea una insignia',
          text: [
            'Haz clic en "Badges". Llena "Key" (un nombre corto sin espacios), nombre, descripción e ícono.',
            'Elige el tipo ("Kind"): Mission (se gana automáticamente) o Credential (la aprueba un instructor). Elige la regla ("Rule", por ejemplo Lessons completed o Total XP) y la meta ("Target"), y haz clic en "Create Badge".',
          ],
          shot: 'badges.png',
          alt: 'La página Badges con el formulario y la lista de insignias',
        },
        {
          title: '2. Aprueba una credencial',
          text: [
            'Haz clic en "Sign off" en una credencial, elige al alumno y haz clic en "Award".',
          ],
        },
        {
          title: '3. Retira una insignia',
          text: [
            '"Retire" la oculta a los alumnos y conserva lo que ya ganaron. "Reactivate" la regresa. "Delete" es solo para insignias que nadie ha ganado.',
          ],
        },
      ],
    },
  },
  {
    slug: 'arcade',
    category: 'engage',
    route: '/arcade',
    keywords: ['arcade', 'leaderboard', 'league', 'public boards', 'tabla', 'liga'],
    en: {
      title: 'Decide whether your organization joins the arcade boards',
      summary: 'Choose the league, public boards and how your company’s name appears.',
      steps: [
        {
          title: '1. Open Arcade',
          text: [
            'Click Arcade. Simulator runs are scored by the server and ranked on score and mistakes, never on speed.',
          ],
          shot: 'arcade.png',
          alt: 'The Arcade settings page with League, Public boards and How we appear',
        },
        {
          title: '2. Choose what to join',
          text: [
            'League: organizations are ranked by average season points per player, once at least five of your people have played.',
            'Public boards: learners can join boards shared with other companies. Each learner still decides, after confirming they are 18 or over, and appears as first initial and last name.',
            'How we appear: show your organization’s name, or type an alias. Click Save.',
          ],
        },
      ],
      tips: [
        'Before turning on public boards, check with your legal or works-council contacts where employee monitoring rules apply.',
        'Arcade results are never used for compliance records.',
      ],
    },
    es: {
      title: 'Decide si tu organización entra a las tablas del arcade',
      summary: 'Elige la liga, las tablas públicas y cómo aparece el nombre de tu empresa.',
      steps: [
        {
          title: '1. Abre Arcade',
          text: [
            'Haz clic en "Arcade". Las partidas del simulador las califica el servidor y se clasifican por puntos y errores, nunca por velocidad.',
          ],
          shot: 'arcade.png',
          alt: 'La página Arcade con League, Public boards y How we appear',
        },
        {
          title: '2. Elige en qué participar',
          text: [
            'League: las organizaciones se clasifican por promedio de puntos de temporada por jugador, cuando al menos cinco de tus personas han jugado.',
            'Public boards: los alumnos pueden entrar a tablas compartidas con otras empresas. Cada alumno decide, tras confirmar que tiene 18 años o más, y aparece con inicial del nombre y apellido.',
            'How we appear: muestra el nombre de tu organización o escribe un alias. Haz clic en "Save".',
          ],
        },
      ],
      tips: [
        'Antes de activar las tablas públicas, consulta con tu área legal o comité de empresa donde apliquen reglas de monitoreo.',
        'Los resultados del arcade nunca se usan para registros de cumplimiento.',
      ],
    },
  },

  // ───────────────────────── Ask Forge (AI)
  {
    slug: 'knowledge-base',
    category: 'ai',
    route: '/knowledge',
    keywords: ['ai', 'knowledge', 'otis', 'ask forge', 'source', 'ia', 'conocimiento', 'fuente'],
    en: {
      title: 'Teach Ask Forge with your own documents',
      summary: 'Add the documents Ask Forge (Otis) answers from, per course or per module.',
      steps: [
        {
          title: '1. Add a source',
          text: [
            'Click Knowledge. Under Add Source, type a Source title and choose the course (and, if you like, one module).',
            'Paste the text, or upload a text, Markdown or text PDF file (2 MB and 40 pages at most). Click Add & Ingest.',
          ],
          shot: 'knowledge.png',
          alt: 'The AI Knowledge Base page with the Add Source form and the list of sources',
        },
        {
          title: '2. Check it was ingested',
          text: [
            'A message shows how many chunks were created, and the source appears in the table. Use Replace to update it or Delete to remove it.',
          ],
        },
      ],
      tips: [
        'Approve only learner-facing material, never quiz answer keys.',
        'Web addresses are not fetched. Paste or upload the text you approve.',
        'A source limited to a module is used only for questions asked from that module’s lessons.',
      ],
    },
    es: {
      title: 'Enseña a Ask Forge con tus propios documentos',
      summary:
        'Agrega los documentos con los que responde Ask Forge (Otis), por curso o por módulo.',
      steps: [
        {
          title: '1. Agrega una fuente',
          text: [
            'Haz clic en "Knowledge". En "Add Source", escribe el título y elige el curso (y, si quieres, un módulo).',
            'Pega el texto o sube un archivo de texto, Markdown o PDF con texto (máximo 2 MB y 40 páginas). Haz clic en "Add & Ingest".',
          ],
          shot: 'knowledge.png',
          alt: 'La página AI Knowledge Base con el formulario Add Source y la lista de fuentes',
        },
        {
          title: '2. Revisa que se cargó',
          text: [
            'Un mensaje muestra cuántos fragmentos se crearon y la fuente aparece en la tabla. Usa "Replace" para actualizarla o "Delete" para quitarla.',
          ],
        },
      ],
      tips: [
        'Aprueba solo material para alumnos, nunca claves de respuestas.',
        'Las direcciones web no se descargan. Pega o sube el texto que apruebes.',
        'Una fuente limitada a un módulo solo se usa en preguntas de las lecciones de ese módulo.',
      ],
    },
  },
  {
    slug: 'coach-review',
    category: 'ai',
    route: '/coach-review',
    keywords: ['coach review', 'unhelpful', 'guardrail', 'ai answers', 'revisión', 'respuestas'],
    en: {
      title: 'Review Ask Forge answers learners flagged',
      summary:
        'Check answers marked not helpful, questions the sources couldn’t answer and anything a guardrail blocked.',
      steps: [
        {
          title: '1. Open Coach review',
          text: [
            'Click Coach review. Use Show to pick which answers to see and Period to pick how far back. Learners are shown under a pseudonym.',
          ],
          shot: 'coach-review.png',
          alt: 'The Coach review page with filters and a list of flagged answers',
        },
        {
          title: '2. Review and fix the cause',
          text: [
            'Read the question, the answer, the sources used and the learner’s note. If the answer was wrong or missing, add or fix a source in Knowledge.',
            'Type a Review note if you like and click Mark reviewed. Reopen brings it back.',
          ],
        },
      ],
    },
    es: {
      title: 'Revisa las respuestas de Ask Forge que marcaron los alumnos',
      summary:
        'Revisa respuestas marcadas como no útiles, preguntas sin respuesta en las fuentes y lo que bloqueó una regla de seguridad.',
      steps: [
        {
          title: '1. Abre Coach review',
          text: [
            'Haz clic en "Coach review". Usa "Show" para elegir qué respuestas ver y "Period" para qué tan atrás. Los alumnos aparecen con un seudónimo.',
          ],
          shot: 'coach-review.png',
          alt: 'La página Coach review con filtros y una lista de respuestas marcadas',
        },
        {
          title: '2. Revisa y corrige la causa',
          text: [
            'Lee la pregunta, la respuesta, las fuentes usadas y la nota del alumno. Si la respuesta estaba mal o faltaba, agrega o corrige una fuente en Knowledge.',
            'Escribe una nota si quieres y haz clic en "Mark reviewed". "Reopen" la regresa.',
          ],
        },
      ],
    },
  },

  // ───────────────────────── Reports and records
  {
    slug: 'analytics',
    category: 'reports',
    route: '/analytics',
    keywords: ['analytics', 'at risk', 'progress', 'activity', 'análisis', 'en riesgo', 'progreso'],
    en: {
      title: 'See progress and who needs a check-in (Analytics)',
      summary:
        'Weekly activity, course progress, lesson results and at-risk learners, filtered by course and cohort.',
      steps: [
        {
          title: '1. Open Analytics and filter',
          text: [
            'Click Analytics. Choose a Course and a Cohort (or leave All), and click Refresh for the latest numbers.',
          ],
          shot: 'analytics.png',
          alt: 'The Analytics page with filters, weekly activity and course progress',
        },
        {
          title: '2. Read the sections',
          text: [
            'Weekly activity: active learners and lessons completed per week. Courses: enrolled, completed and average progress. Lessons in this course (when one course is picked): how many got it right first try.',
            'At-risk learners: anyone with no recent activity, an overdue assignment, progress well behind the group or low first-try scores. The page states the exact rules used.',
          ],
        },
      ],
    },
    es: {
      title: 'Mira el progreso y a quién darle seguimiento (Analytics)',
      summary:
        'Actividad semanal, progreso por curso, resultados por lección y alumnos en riesgo, filtrados por curso y cohorte.',
      steps: [
        {
          title: '1. Abre Analytics y filtra',
          text: [
            'Haz clic en "Analytics". Elige un curso y una cohorte (o deja All) y haz clic en "Refresh" para ver lo más reciente.',
          ],
          shot: 'analytics.png',
          alt: 'La página Analytics con filtros, actividad semanal y progreso por curso',
        },
        {
          title: '2. Lee las secciones',
          text: [
            'Weekly activity: alumnos activos y lecciones terminadas por semana. Courses: inscritos, terminados y progreso promedio. Lessons in this course (al elegir un curso): cuántos acertaron al primer intento.',
            'At-risk learners: quien no tiene actividad reciente, tiene una asignación vencida, va muy atrás del grupo o tiene bajos aciertos al primer intento. La página muestra las reglas exactas.',
          ],
        },
      ],
    },
  },
  {
    slug: 'compliance-report',
    category: 'reports',
    route: '/client-report',
    keywords: [
      'compliance',
      'report',
      'pdf',
      'powerpoint',
      'overdue',
      'certificates',
      'cumplimiento',
      'informe',
      'vencido',
    ],
    en: {
      title: 'Run the compliance & competency report (PDF or PowerPoint)',
      summary:
        'Your standing today plus quiz, simulator and evaluation results for a period, ready to send or present.',
      steps: [
        {
          title: '1. Choose the period and filters',
          text: [
            'Click Client report. Set From and To, and optionally a Course and Cohort. Click Run report.',
          ],
          shot: 'client-report.png',
          alt: 'The Compliance & competency report with filters, download options and the summary',
        },
        {
          title: '2. Read it on screen',
          text: [
            'Sections include compliance by course, cohort, position and supervisor; overdue training; expiring certificates; practical evaluations; regulatory coverage; quiz and simulator results; topics to reinforce; the monthly trend and the learner roster.',
          ],
        },
        {
          title: '3. Download',
          text: [
            'Under Download, pick PDF or PowerPoint and click the download button. Learner roster CSV gives a spreadsheet, and Certificates (PDF) gives every certificate in one file.',
          ],
        },
      ],
      tips: [
        'Compliance is always your standing today. The From and To dates only change the quiz, simulator and knowledge-check sections.',
      ],
    },
    es: {
      title: 'Genera el informe de cumplimiento y competencia (PDF o PowerPoint)',
      summary:
        'Tu situación de hoy más los resultados de exámenes, simulador y evaluaciones de un periodo, listo para enviar o presentar.',
      steps: [
        {
          title: '1. Elige el periodo y los filtros',
          text: [
            'Haz clic en "Client report". Pon "From" y "To", y si quieres un curso y una cohorte. Haz clic en "Run report".',
          ],
          shot: 'client-report.png',
          alt: 'El informe Compliance & competency con filtros, opciones de descarga y el resumen',
        },
        {
          title: '2. Léelo en pantalla',
          text: [
            'Incluye cumplimiento por curso, cohorte, puesto y supervisor; formación vencida; certificados por vencer; evaluaciones prácticas; cobertura normativa; resultados de exámenes y simulador; temas a reforzar; la tendencia mensual y la lista de alumnos.',
          ],
        },
        {
          title: '3. Descarga',
          text: [
            'En "Download", elige PDF o PowerPoint y haz clic en el botón de descarga. "Learner roster CSV" da una hoja de cálculo y "Certificates (PDF)" todos los certificados en un archivo.',
          ],
        },
      ],
      tips: [
        'El cumplimiento siempre es tu situación de hoy. Las fechas From y To solo cambian las secciones de exámenes, simulador y verificaciones.',
      ],
    },
  },
  {
    slug: 'csv-reports',
    category: 'reports',
    route: '/reports',
    keywords: ['csv', 'export', 'excel', 'enrollments', 'members', 'exportar'],
    en: {
      title: 'Export members and enrollments to a spreadsheet',
      summary: 'Download CSV files you can open in Excel or Google Sheets.',
      steps: [
        {
          title: '1. Open Reports',
          text: [
            'Click Reports. The table shows each enrollment: name, email, course, progress, completed, due and last activity.',
            'Click Export Members CSV or Export Enrollments CSV. The file downloads to your computer.',
          ],
          shot: 'reports.png',
          alt: 'The Reports page with the two export buttons and the enrollments table',
        },
      ],
    },
    es: {
      title: 'Exporta miembros e inscripciones a una hoja de cálculo',
      summary: 'Descarga archivos CSV que puedes abrir en Excel o Google Sheets.',
      steps: [
        {
          title: '1. Abre Reports',
          text: [
            'Haz clic en "Reports". La tabla muestra cada inscripción: nombre, correo, curso, progreso, terminado, fecha límite y última actividad.',
            'Haz clic en "Export Members CSV" o "Export Enrollments CSV". El archivo se descarga a tu computadora.',
          ],
          shot: 'reports.png',
          alt: 'La página Reports con los dos botones de exportar y la tabla de inscripciones',
        },
      ],
    },
  },
  {
    slug: 'audit-log',
    category: 'reports',
    route: '/audit',
    keywords: ['audit', 'evidence', 'who changed', 'auditoría', 'evidencia'],
    en: {
      title: 'Look up who did what (Audit log)',
      summary:
        'Every sign-in, permission change and sensitive action, newest first, with CSV export for auditors.',
      steps: [
        {
          title: '1. Search the log',
          text: [
            'Click Audit log. Type part of an Action (for example "member.role" or "auth."), set From and To, and click Search. Load more shows older entries.',
            'Click Export CSV to send an auditor exactly what you see.',
          ],
          shot: 'audit.png',
          alt: 'The Audit log with filters and a list of events',
        },
      ],
      tips: ['Entries can’t be edited or deleted, by anyone.'],
    },
    es: {
      title: 'Averigua quién hizo qué (Audit log)',
      summary:
        'Cada inicio de sesión, cambio de permisos y acción delicada, lo más nuevo primero, con exportación CSV para auditores.',
      steps: [
        {
          title: '1. Busca en el registro',
          text: [
            'Haz clic en "Audit log". Escribe parte de una acción (por ejemplo "member.role" o "auth."), pon "From" y "To" y haz clic en "Search". "Load more" muestra lo más antiguo.',
            'Haz clic en "Export CSV" para darle a un auditor exactamente lo que ves.',
          ],
          shot: 'audit.png',
          alt: 'El Audit log con filtros y una lista de eventos',
        },
      ],
      tips: ['Nadie puede editar ni borrar las entradas.'],
    },
  },
  {
    slug: 'certificate-delivery',
    category: 'reports',
    status: 'coming',
    keywords: ['certificate', 'email', 'completion', 'certificado', 'correo'],
    en: {
      title: 'Certificate and completion emails',
      summary: 'How certificates reach learners and admins when a course is finished.',
      steps: [],
    },
    es: {
      title: 'Correos de certificado y de curso terminado',
      summary: 'Cómo llegan los certificados a alumnos y administradores al terminar un curso.',
      steps: [],
    },
  },

  // ───────────────────────── Connect other systems
  {
    slug: 'scorm-import-export',
    category: 'connect',
    route: '/standards',
    keywords: ['scorm', 'cmi5', 'lms', 'import', 'export', 'package', 'paquete', 'importar'],
    en: {
      title: 'Import a SCORM package, or export a course to another LMS',
      summary:
        'Bring in SCORM 1.2 or 2004 courses, and give another LMS a small package that opens the course in Forge.',
      steps: [
        {
          title: '1. Import a SCORM package',
          text: [
            'Click SCORM in the menu. Type a Package title, choose the SCORM ZIP (up to 50 MB) and click Upload package.',
            'Processing runs in the background. Click Refresh status until it shows ready (or failed, with the reason).',
          ],
          shot: 'scorm.png',
          alt: 'The SCORM packages page with the upload form, the package list and the export section',
        },
        {
          title: '2. Add it to a course',
          text: [
            'Under Attach a ready package as a new lesson, pick the Course and Module, give the lesson a title and click Add lesson.',
          ],
        },
        {
          title: '3. Export for another LMS',
          text: [
            'Under Export for an LMS, pick a published course and the Format (SCORM 1.2 or cmi5). For SCORM, type the LMS origins (the https:// address the LMS serves content from), then click Create export.',
            'Download package and upload it to the other LMS. Learners sign in with their Forge account and their progress, completion and score are reported back.',
          ],
        },
      ],
      tips: [
        'Upload only content you trust and have permission to use. It runs on a separate, isolated address.',
        'Revoke stops an export from opening.',
      ],
    },
    es: {
      title: 'Importa un paquete SCORM o exporta un curso a otro LMS',
      summary:
        'Trae cursos SCORM 1.2 o 2004 y dale a otro LMS un paquete pequeño que abre el curso en Forge.',
      steps: [
        {
          title: '1. Importa un paquete SCORM',
          text: [
            'Haz clic en "SCORM" en el menú. Escribe el título, elige el ZIP SCORM (hasta 50 MB) y haz clic en "Upload package".',
            'El proceso corre en segundo plano. Haz clic en "Refresh status" hasta que diga ready (o failed, con el motivo).',
          ],
          shot: 'scorm.png',
          alt: 'La página de paquetes SCORM con el formulario de carga, la lista de paquetes y la sección de exportar',
        },
        {
          title: '2. Agrégalo a un curso',
          text: [
            'En "Attach a ready package as a new lesson", elige el curso y el módulo, ponle título a la lección y haz clic en "Add lesson".',
          ],
        },
        {
          title: '3. Exporta para otro LMS',
          text: [
            'En "Export for an LMS", elige un curso publicado y el formato (SCORM 1.2 o cmi5). Para SCORM, escribe los orígenes del LMS (la dirección https:// desde donde sirve el contenido) y haz clic en "Create export".',
            'Usa "Download package" y súbelo al otro LMS. Los alumnos entran con su cuenta de Forge y su progreso, terminación y calificación se reportan de vuelta.',
          ],
        },
      ],
      tips: [
        'Sube solo contenido de confianza y con permiso de uso. Se ejecuta en una dirección aparte y aislada.',
        '"Revoke" impide que una exportación se abra.',
      ],
    },
  },
  {
    slug: 'lrs-xapi',
    category: 'connect',
    route: '/lrs',
    keywords: ['xapi', 'lrs', 'learning record store', 'lms', 'registros'],
    en: {
      title: 'Send training records to your company’s LRS (xAPI)',
      summary:
        'If your company keeps training records in its own system, Forge can send each learner’s progress there.',
      steps: [
        {
          title: '1. Connect',
          text: [
            'Click LRS. Type the LRS address (its xAPI endpoint), the Key and the Secret your LMS team gives you.',
            'Choose how learners are named: Forge account number only (no personal details leave Forge) or work email.',
            'Click Connect and test (Save and test once connected). The test only reads from your LRS; it writes nothing. Test again repeats it, and Disconnect removes the connection.',
          ],
          shot: 'lrs.png',
          alt: 'The LRS page with the address, key, secret and naming choices',
        },
        {
          title: '2. Check delivery',
          text: [
            'Delivery shows when records were last sent and the latest error. After fixing a problem, click Send failed records again.',
          ],
        },
      ],
      tips: [
        'Names are never sent. Only records made while connected are sent; earlier history stays in Forge’s reports.',
        'Untick Send records now to pause without losing the settings.',
      ],
    },
    es: {
      title: 'Envía los registros de formación al LRS de tu empresa (xAPI)',
      summary:
        'Si tu empresa guarda la formación en su propio sistema, Forge puede enviarle el progreso de cada alumno.',
      steps: [
        {
          title: '1. Conecta',
          text: [
            'Haz clic en "LRS". Escribe la dirección del LRS (su endpoint xAPI), la clave ("Key") y el secreto ("Secret") que te da tu equipo de LMS.',
            'Elige cómo se nombra a los alumnos: solo número de cuenta de Forge (ningún dato personal sale de Forge) o correo de trabajo.',
            'Haz clic en "Connect and test" ("Save and test" si ya está conectado). La prueba solo lee de tu LRS; no escribe nada. "Test again" la repite y "Disconnect" quita la conexión.',
          ],
          shot: 'lrs.png',
          alt: 'La página LRS con la dirección, clave, secreto y opciones de nombre',
        },
        {
          title: '2. Revisa el envío',
          text: [
            '"Delivery" muestra cuándo se enviaron los registros por última vez y el último error. Tras corregir un problema, haz clic en "Send failed records again".',
          ],
        },
      ],
      tips: [
        'Nunca se envían nombres. Solo se envían los registros hechos mientras está conectado; el historial anterior queda en los informes de Forge.',
        'Desmarca "Send records now" para pausar sin perder la configuración.',
      ],
    },
  },

  // ───────────────────────── Your organization
  {
    slug: 'branding',
    category: 'settings',
    route: '/branding',
    keywords: ['branding', 'logo', 'colours', 'colors', 'marca', 'colores'],
    en: {
      title: 'Add your logo and colours (Branding)',
      summary: 'Make the learner portal look like your company.',
      steps: [
        {
          title: '1. Logo, icon and font',
          text: [
            'Click Branding. Paste a Logo URL and a Favicon URL (web addresses of the pictures), type a Font Family if you have one, and the Email From Name learners see on emails. Email language sets the language of everyone’s emails (invites, resets, reminders); a person’s own choice on Members wins.',
          ],
          shot: 'branding.png',
          alt: 'The Branding page with logo, favicon, font, email name and colours',
        },
        {
          title: '2. Colours',
          text: [
            'Under Colors, pick Primary, Surface, Accent, Text and Text Muted with the colour picker or type a hex code. Check the Preview, then click Save.',
          ],
        },
      ],
      tips: [
        'Keep text dark on light colours (or light on dark) so everyone can read it, including people with low vision.',
      ],
    },
    es: {
      title: 'Agrega tu logo y colores (Branding)',
      summary: 'Haz que el portal del alumno se vea como tu empresa.',
      steps: [
        {
          title: '1. Logo, ícono y fuente',
          text: [
            'Haz clic en "Branding". Pega la dirección web del logo ("Logo URL") y del ícono ("Favicon URL"), escribe la fuente si tienes una y el nombre que verán los alumnos en los correos ("Email From Name"). "Email language" fija el idioma de los correos de todos (invitaciones, contraseñas, recordatorios); gana lo que se elija para una persona en "Members".',
          ],
          shot: 'branding.png',
          alt: 'La página Branding con logo, ícono, fuente, nombre de correo y colores',
        },
        {
          title: '2. Colores',
          text: [
            'En "Colors", elige Primary, Surface, Accent, Text y Text Muted con el selector o escribe el código hex. Revisa "Preview" y haz clic en "Save".',
          ],
        },
      ],
      tips: [
        'Usa texto oscuro sobre colores claros (o claro sobre oscuros) para que todos puedan leer, incluso con baja visión.',
      ],
    },
  },

  // ───────────────────────── Security and support
  {
    slug: 'two-step-and-password',
    category: 'security',
    route: '/security',
    keywords: [
      'mfa',
      '2fa',
      'two-step',
      'authenticator',
      'password',
      'recovery codes',
      'dos pasos',
      'contraseña',
    ],
    en: {
      title: 'Set up two-step sign-in and change your password',
      summary:
        'Protect your admin account with an authenticator app, keep recovery codes and sign out other devices.',
      steps: [
        {
          title: '1. Open Security',
          text: ['Click Security next to your email at the top right.'],
          shot: 'security.png',
          alt: 'The Security page with two-step sign-in, password and sessions',
        },
        {
          title: '2. Turn on two-step sign-in',
          text: [
            'Click Set up authenticator app and scan the QR code with an app such as Google Authenticator, Microsoft Authenticator or 1Password. Type the 6-digit code it shows and click Turn on.',
            'Save the recovery codes somewhere safe, like a password manager. Each works once if you lose your phone. Click I’ve saved them.',
          ],
        },
        {
          title: '3. Change your password or sign out elsewhere',
          text: [
            'Under Password, type your current and new password (at least 8 characters) and click Change password. Your other devices are signed out.',
            'Under Sessions, Sign out of all other devices ends every session but this one.',
          ],
        },
      ],
      tips: [
        'Admins must use two-step sign-in. If you lose your phone and your codes, ask another admin or open a ticket with Soteria Forge support.',
      ],
    },
    es: {
      title: 'Configura el inicio de sesión en dos pasos y cambia tu contraseña',
      summary:
        'Protege tu cuenta de administrador con una app autenticadora, guarda códigos de recuperación y cierra sesión en otros dispositivos.',
      steps: [
        {
          title: '1. Abre Security',
          text: ['Haz clic en "Security" junto a tu correo, arriba a la derecha.'],
          shot: 'security.png',
          alt: 'La página Security con inicio de sesión en dos pasos, contraseña y sesiones',
        },
        {
          title: '2. Activa los dos pasos',
          text: [
            'Haz clic en "Set up authenticator app" y escanea el código QR con una app como Google Authenticator, Microsoft Authenticator o 1Password. Escribe el código de 6 dígitos y haz clic en "Turn on".',
            'Guarda los códigos de recuperación en un lugar seguro, como un gestor de contraseñas. Cada uno funciona una vez si pierdes el teléfono. Haz clic en "I’ve saved them".',
          ],
        },
        {
          title: '3. Cambia tu contraseña o cierra otras sesiones',
          text: [
            'En "Password", escribe la actual y la nueva (mínimo 8 caracteres) y haz clic en "Change password". Tus otros dispositivos se cierran.',
            'En "Sessions", "Sign out of all other devices" cierra todas las sesiones menos esta.',
          ],
        },
      ],
      tips: [
        'Los administradores deben usar los dos pasos. Si pierdes el teléfono y los códigos, pide ayuda a otro administrador o abre un ticket con soporte de Soteria Forge.',
      ],
    },
  },
  {
    slug: 'access-review',
    category: 'security',
    route: '/access-review',
    keywords: ['access review', 'quarterly', 'soc 2', 'revisión de accesos', 'trimestral'],
    en: {
      title: 'Do the quarterly access review',
      summary:
        'Check who holds admin and instructor rights, fix anything out of date and sign it off.',
      steps: [
        {
          title: '1. Check the list',
          text: [
            'Click Access review. Each row shows an account, its role, status, whether two-step sign-in is on and the last sign-in.',
            'Deactivate or change anyone who no longer needs their role (on Members).',
          ],
          shot: 'access-review.png',
          alt: 'The Access review page with the accounts table and the sign-off box',
        },
        {
          title: '2. Sign off',
          text: [
            'Type Notes (what you changed, or "no changes") and click Sign off review. Export CSV keeps a copy for your records.',
          ],
        },
      ],
      tips: [
        'Do it at least once a quarter. The page shows when it was last signed off and by whom.',
      ],
    },
    es: {
      title: 'Haz la revisión trimestral de accesos',
      summary:
        'Revisa quién tiene permisos de administrador e instructor, corrige lo que no esté al día y fírmalo.',
      steps: [
        {
          title: '1. Revisa la lista',
          text: [
            'Haz clic en "Access review". Cada fila muestra una cuenta, su rol, estado, si tiene los dos pasos y su último inicio de sesión.',
            'Desactiva o cambia (en Members) a quien ya no necesite su rol.',
          ],
          shot: 'access-review.png',
          alt: 'La página Access review con la tabla de cuentas y el recuadro para firmar',
        },
        {
          title: '2. Firma',
          text: [
            'Escribe notas (qué cambiaste, o "sin cambios") y haz clic en "Sign off review". "Export CSV" guarda una copia para tus registros.',
          ],
        },
      ],
      tips: [
        'Hazlo al menos una vez por trimestre. La página muestra cuándo se firmó por última vez y quién lo hizo.',
      ],
    },
  },
  {
    slug: 'support-tickets',
    category: 'security',
    route: '/support',
    keywords: ['support', 'ticket', 'help', 'soporte', 'ayuda'],
    en: {
      title: 'Answer learners’ support tickets',
      summary: 'Read and reply to tickets from your learners, and track each one to done.',
      steps: [
        {
          title: '1. Open the inbox',
          text: [
            'Click the Support tickets tile on Home. Filter with Show, or search by ticket number, name or words in the ticket.',
            'For the full picture-by-picture guide, click "How to answer tickets" on that page.',
          ],
          shot: 'support.png',
          alt: 'The Support tickets inbox with filters and tickets',
        },
        {
          title: '2. Reply and set the status',
          text: [
            'Open a ticket, type in Reply to the learner, choose the status to set and click Send reply. A learner’s reply opens the ticket again.',
          ],
        },
      ],
      tips: [
        'Tickets can’t be deleted: close them. Soteria Forge support can see and answer your tickets too.',
      ],
    },
    es: {
      title: 'Responde los tickets de soporte de tus alumnos',
      summary: 'Lee y responde los tickets de tus alumnos y sigue cada uno hasta terminar.',
      steps: [
        {
          title: '1. Abre la bandeja',
          text: [
            'Haz clic en el mosaico "Support tickets" en Home. Filtra con "Show" o busca por número, nombre o palabras del ticket.',
            'Para la guía completa con fotos, haz clic en "How to answer tickets" en esa página.',
          ],
          shot: 'support.png',
          alt: 'La bandeja Support tickets con filtros y tickets',
        },
        {
          title: '2. Responde y define el estado',
          text: [
            'Abre un ticket, escribe en "Reply to the learner", elige el estado y haz clic en "Send reply". Si el alumno responde, el ticket se vuelve a abrir.',
          ],
        },
      ],
      tips: [
        'Los tickets no se pueden borrar: ciérralos. El soporte de Soteria Forge también puede ver y responder tus tickets.',
      ],
    },
  },
  {
    slug: 'error-log',
    category: 'security',
    route: '/errors',
    keywords: ['error', 'crash', 'bug', 'broken', 'falla', 'error'],
    en: {
      title: 'Check the error log when something breaks',
      summary:
        'See server errors and app crashes from your organization, and copy one for support.',
      steps: [
        {
          title: '1. Open the error log',
          text: [
            'Click the Error log tile on Home. Pick the Period and Where (Forge server or app crashes), or search.',
            'Open "How to read this page" at the top for what each part means.',
          ],
          shot: 'errors.png',
          alt: 'The Error log with totals, filters and a list of errors',
        },
        {
          title: '2. Send it to support',
          text: [
            'Click an error to open it, then Copy for support and paste it into a support ticket.',
          ],
        },
      ],
    },
    es: {
      title: 'Revisa el registro de errores cuando algo falla',
      summary:
        'Mira los errores del servidor y las fallas de la app de tu organización, y copia uno para soporte.',
      steps: [
        {
          title: '1. Abre el registro de errores',
          text: [
            'Haz clic en el mosaico "Error log" en Home. Elige el periodo ("Period") y dónde ("Where": servidor o fallas de la app), o busca.',
            'Abre "How to read this page" arriba para saber qué significa cada parte.',
          ],
          shot: 'errors.png',
          alt: 'El Error log con totales, filtros y una lista de errores',
        },
        {
          title: '2. Envíalo a soporte',
          text: [
            'Haz clic en un error para abrirlo, luego en "Copy for support" y pégalo en un ticket de soporte.',
          ],
        },
      ],
    },
  },
];

const FAQS: readonly WikiFaq[] = [
  {
    category: 'people',
    slug: 'invite-members',
    en: {
      q: 'Someone says their invite link doesn’t work.',
      a: 'Invite links last 7 days. On Members, the line under their status says whether the email was sent or failed. Ask them to check spam, then click Resend invite; you can also copy the new link and send it yourself. If emails still don’t arrive, open a support ticket.',
    },
    es: {
      q: 'Alguien dice que su enlace de invitación no funciona.',
      a: 'Los enlaces de invitación duran 7 días. En "Members", la línea bajo su estado dice si el correo se envió o falló. Pídele que revise spam y haz clic en "Resend invite"; también puedes copiar el enlace nuevo y enviarlo tú. Si aún no llegan los correos, abre un ticket de soporte.',
    },
  },
  {
    category: 'people',
    slug: 'field-workers-pins',
    en: {
      q: 'A worker forgot their PIN or it says PIN locked.',
      a: 'On Members, click Reset PIN in their row. The new PIN is shown once: hand it over straight away. Learners see "Forgot your PIN? Ask your supervisor." on the sign-in page.',
    },
    es: {
      q: 'Un trabajador olvidó su PIN o dice PIN locked.',
      a: 'En Members, haz clic en "Reset PIN" en su fila. El nuevo PIN se muestra una sola vez: entrégalo de inmediato.',
    },
  },
  {
    category: 'people',
    en: {
      q: 'Someone forgot their password.',
      a: 'They click "Forgot password?" on the sign-in page and follow the link in the email. If they have no email on their account, give them a PIN on Members instead (Give PIN or Reset PIN).',
    },
    es: {
      q: 'Alguien olvidó su contraseña.',
      a: 'Hace clic en "Forgot password?" en la página de inicio de sesión y sigue el enlace del correo. Si su cuenta no tiene correo, dale un PIN en Members ("Give PIN" o "Reset PIN").',
    },
  },
  {
    category: 'people',
    slug: 'change-role-deactivate',
    en: {
      q: 'What is the difference between learner, instructor and tenant_admin?',
      a: 'Learners take training. Instructors also build content, run live classes, record practical evaluations and sign off credentials. Tenant admins can do everything in the admin app, including inviting people and changing roles.',
    },
    es: {
      q: '¿Qué diferencia hay entre learner, instructor y tenant_admin?',
      a: 'Learner toma la formación. Instructor además crea contenido, da clases en vivo, registra evaluaciones prácticas y aprueba credenciales. Tenant admin puede hacer todo en la app de administración, incluso invitar personas y cambiar roles.',
    },
  },
  {
    category: 'people',
    slug: 'change-role-deactivate',
    en: {
      q: 'Does deactivating someone delete their training records?',
      a: 'No. They can’t sign in any more, but their history stays in reports and the audit log. Reactivate them any time.',
    },
    es: {
      q: '¿Desactivar a alguien borra sus registros de formación?',
      a: 'No. Ya no puede entrar, pero su historial se queda en los informes y en el audit log. Puedes reactivarlo cuando quieras.',
    },
  },
  {
    category: 'content',
    slug: 'build-a-course',
    en: {
      q: 'Learners can’t see my new course.',
      a: 'Check that it is published (Courses, Publish) and that they have it: assign it on the course page, or require it for their position in the training matrix.',
    },
    es: {
      q: 'Los alumnos no ven mi curso nuevo.',
      a: 'Revisa que esté publicado (Courses, Publish) y que lo tengan: asígnalo en la página del curso o hazlo obligatorio para su puesto en la matriz de formación.',
    },
  },
  {
    category: 'content',
    slug: 'offline-and-certificate-validity',
    en: {
      q: 'Can learners train without Wi-Fi?',
      a: 'Yes, for courses with Available offline turned on. They download the course on their device while connected; uploaded videos, pictures and narration then play offline, and progress syncs when they reconnect. YouTube and Vimeo lessons still need a connection.',
    },
    es: {
      q: '¿Pueden los alumnos entrenar sin Wi-Fi?',
      a: 'Sí, en los cursos con "Available offline" activado. Descargan el curso mientras tienen conexión; los videos, fotos y narración subidos funcionan sin internet y el progreso se sincroniza al reconectarse. YouTube y Vimeo siguen necesitando conexión.',
    },
  },
  {
    category: 'content',
    slug: 'offline-and-certificate-validity',
    en: {
      q: 'How does someone check a certificate is real?',
      a: 'Scan the QR code on the certificate, or type its code at soteriaforge.online/verify. It shows whether it is current, expired, renewed or withdrawn. No sign-in is needed.',
    },
    es: {
      q: '¿Cómo se comprueba que un certificado es real?',
      a: 'Escanea el código QR del certificado o escribe su código en soteriaforge.online/verify. Muestra si está vigente, vencido, renovado o retirado. No hace falta iniciar sesión.',
    },
  },
  {
    category: 'assign',
    slug: 'training-matrix',
    en: {
      q: 'Should I assign courses one by one or use the training matrix?',
      a: 'Use the matrix for training everyone in a job must take: new hires get it automatically, with refreshers. Use Assign on the course page for one-off training.',
    },
    es: {
      q: '¿Asigno cursos uno por uno o uso la matriz de formación?',
      a: 'Usa la matriz para la formación que todo el puesto debe tomar: los nuevos la reciben solos, con repasos. Usa "Assign" en la página del curso para formación puntual.',
    },
  },
  {
    category: 'assign',
    slug: 'training-matrix',
    en: {
      q: 'Who gets training reminders?',
      a: 'The employee by email, and their supervisor according to the Reminders tab. People without a company email always have their notices sent to their supervisor.',
    },
    es: {
      q: '¿Quién recibe los recordatorios de formación?',
      a: 'El empleado por correo, y su supervisor según la pestaña Reminders. Quien no tiene correo de la empresa siempre recibe sus avisos a través de su supervisor.',
    },
  },
  {
    category: 'assign',
    slug: 'practical-evaluations',
    en: {
      q: 'I recorded a practical evaluation with a mistake.',
      a: 'Records can’t be edited, so the history stays honest. Click Record a correction on it: the new record supersedes the old one, which is kept unchanged.',
    },
    es: {
      q: 'Registré una evaluación práctica con un error.',
      a: 'Los registros no se editan para que el historial sea fiel. Haz clic en "Record a correction": el registro nuevo reemplaza al anterior, que se conserva sin cambios.',
    },
  },
  {
    category: 'ai',
    slug: 'knowledge-base',
    en: {
      q: 'Ask Forge gave a wrong or empty answer.',
      a: 'Check Coach review for that question. Usually a source is missing or out of date: add or replace it in Knowledge, then mark the item reviewed.',
    },
    es: {
      q: 'Ask Forge dio una respuesta incorrecta o vacía.',
      a: 'Busca esa pregunta en Coach review. Normalmente falta una fuente o está desactualizada: agrégala o reemplázala en Knowledge y marca el elemento como revisado.',
    },
  },
  {
    category: 'reports',
    slug: 'compliance-report',
    en: {
      q: 'Which report should I send to a client or an auditor?',
      a: 'The Compliance & competency report (PDF or PowerPoint) for the big picture, with the certificates PDF. For evidence of who changed what, export the Audit log as CSV.',
    },
    es: {
      q: '¿Qué informe le envío a un cliente o a un auditor?',
      a: 'El informe "Compliance & competency" (PDF o PowerPoint) para el panorama general, con el PDF de certificados. Como evidencia de quién cambió qué, exporta el Audit log en CSV.',
    },
  },
  {
    category: 'security',
    slug: 'two-step-and-password',
    en: {
      q: 'I lost my phone with my authenticator app.',
      a: 'Sign in with one of your recovery codes, then set up two-step sign-in again on Security. No codes left? Open a ticket with Soteria Forge support from another admin’s account, or email support@soteriaforge.online with your Tenant ID.',
    },
    es: {
      q: 'Perdí el teléfono con mi app autenticadora.',
      a: 'Entra con uno de tus códigos de recuperación y configura de nuevo los dos pasos en Security. ¿Ya no tienes códigos? Abre un ticket con soporte desde la cuenta de otro administrador, o escribe a support@soteriaforge.online con tu Tenant ID.',
    },
  },
  {
    category: 'security',
    en: {
      q: 'How do I get help from Soteria Forge?',
      a: 'Open a support ticket (learners do it from the portal; admins can reply to any ticket in Support tickets), or email support@soteriaforge.online with your 6-digit Tenant ID.',
    },
    es: {
      q: '¿Cómo pido ayuda a Soteria Forge?',
      a: 'Abre un ticket de soporte (los alumnos lo hacen desde el portal; los administradores responden en Support tickets), o escribe a support@soteriaforge.online con tu Tenant ID de 6 dígitos.',
    },
  },
  {
    category: 'start',
    slug: 'find-your-way',
    en: {
      q: 'Is the Tenant ID a password? Can I share it?',
      a: 'It is not a password, so sharing it with your course builders and support is fine. Everyone still signs in with their own account.',
    },
    es: {
      q: '¿El Tenant ID es una contraseña? ¿Lo puedo compartir?',
      a: 'No es una contraseña, así que puedes compartirlo con quienes crean cursos y con soporte. Cada quien igual entra con su propia cuenta.',
    },
  },
];

export const ADMIN_WIKI: WikiBook = {
  en: {
    title: 'Admin wiki and FAQ',
    intro:
      'Step-by-step guides for every page in the admin app, each with a picture, plus answers to the questions admins ask most. Search, or pick a topic.',
  },
  es: {
    title: 'Wiki y preguntas frecuentes para administradores',
    intro:
      'Guías paso a paso para cada página de la app de administración, cada una con una imagen, y respuestas a las preguntas más comunes. Busca o elige un tema.',
  },
  assetBase: 'assets/wiki/admin',
  categories: CATEGORIES,
  articles: ARTICLES,
  faqs: FAQS,
};
