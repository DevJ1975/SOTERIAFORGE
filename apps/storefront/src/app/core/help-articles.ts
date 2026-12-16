/**
 * Help center articles for the public site (/support/help), in English and Spanish.
 *
 * Keep every step true to the product: name buttons exactly as the apps show them. The
 * apps' buttons are in English, so the Spanish articles quote the English label and say
 * what it means the first time. Add an article here and it gets its own page, a card on
 * the help center, and a place in search; nothing else to wire up.
 */

export type HelpLang = 'en' | 'es';
export type HelpAudience = 'learners' | 'admins' | 'instructors';

export const HELP_LANGS: readonly HelpLang[] = ['en', 'es'];

export interface HelpText {
  title: string;
  /** One sentence: what the article helps you do. Also the page's meta description. */
  summary: string;
  steps: readonly string[];
  tips?: readonly string[];
}

export interface HelpArticle {
  slug: string;
  audience: HelpAudience;
  /** Reading time in minutes. */
  minutes: number;
  en: HelpText;
  es: HelpText;
}

export interface HelpAudienceInfo {
  id: HelpAudience;
  en: { name: string; intro: string };
  es: { name: string; intro: string };
}

export const HELP_AUDIENCES: readonly HelpAudienceInfo[] = [
  {
    id: 'learners',
    en: { name: 'Learners', intro: 'Signing in, lessons, the simulator, live classes and Otis.' },
    es: {
      name: 'Estudiantes',
      intro: 'Iniciar sesión, lecciones, el simulador, clases en vivo y Otis.',
    },
  },
  {
    id: 'admins',
    en: {
      name: 'Training admins',
      intro: 'Setting up your company, people, the training matrix, courses and reports.',
    },
    es: {
      name: 'Administradores de formación',
      intro: 'Configurar tu empresa, personas, la matriz de formación, cursos e informes.',
    },
  },
  {
    id: 'instructors',
    en: {
      name: 'Instructors',
      intro: 'Live classes, practical evaluations and keeping Otis accurate.',
    },
    es: {
      name: 'Instructores',
      intro: 'Clases en vivo, evaluaciones prácticas y mantener a Otis preciso.',
    },
  },
];

/** Labels used around the articles (headings, buttons, search). */
export const HELP_UI = {
  en: {
    eyebrow: 'Help center',
    heading: 'How-to guides for every role.',
    lede: 'Short, step-by-step articles for learners, training admins and instructors.',
    search: 'Search the help center',
    searchPlaceholder: 'Try “PIN”, “certificate” or “live class”',
    all: 'All',
    none: 'No articles match that search. Try a shorter word, or send us a request.',
    steps: 'Steps',
    tips: 'Good to know',
    minutes: 'min read',
    back: 'All help articles',
    related: 'More for',
    stillStuck: 'Still stuck?',
    stillStuckBody: 'Send a request and a real person replies within one business day.',
    request: 'Send a request',
    language: 'Language',
    notFound: 'We couldn’t find that article.',
  },
  es: {
    eyebrow: 'Centro de ayuda',
    heading: 'Guías prácticas para cada función.',
    lede: 'Artículos breves, paso a paso, para estudiantes, administradores de formación e instructores.',
    search: 'Buscar en el centro de ayuda',
    searchPlaceholder: 'Prueba “PIN”, “certificado” o “clase en vivo”',
    all: 'Todos',
    none: 'Ningún artículo coincide. Prueba una palabra más corta o envíanos una solicitud.',
    steps: 'Pasos',
    tips: 'Bueno saber',
    minutes: 'min de lectura',
    back: 'Todos los artículos de ayuda',
    related: 'Más para',
    stillStuck: '¿Sigues con dudas?',
    stillStuckBody: 'Envía una solicitud y una persona real te responde en un día hábil.',
    request: 'Enviar una solicitud',
    language: 'Idioma',
    notFound: 'No encontramos ese artículo.',
  },
} as const;

export const HELP_ARTICLES: readonly HelpArticle[] = [
  // ── Learners ──────────────────────────────────────────────────────────────
  {
    slug: 'sign-in-first-time',
    audience: 'learners',
    minutes: 2,
    en: {
      title: 'Sign in for the first time',
      summary: 'Get into your company’s Forge site with an email invite or a username and PIN.',
      steps: [
        'If you got an invite email, open it and choose a password of at least 8 characters. That signs you in.',
        'Next time, go to soteriaforge.online, choose Student login and enter your company’s Forge address or its 6-digit Tenant ID.',
        'Sign in with your email and password.',
        'On a shared iPad or phone at work, choose Username & PIN, then type the username and 6-digit PIN your supervisor gave you.',
        'The first time you sign in, a short tour shows you around. Skip it if you like, and replay it any time with Take the tour at the bottom of the page.',
      ],
      tips: [
        'Your training admin has the Tenant ID. It’s also on the admin console home page.',
        'After several wrong tries, sign-in pauses for a while. Wait, then try again, or ask your supervisor.',
      ],
    },
    es: {
      title: 'Inicia sesión por primera vez',
      summary:
        'Entra al sitio Forge de tu empresa con una invitación por correo o con usuario y PIN.',
      steps: [
        'Si recibiste una invitación por correo, ábrela y elige una contraseña de al menos 8 caracteres. Así quedas dentro.',
        'La próxima vez, ve a soteriaforge.online, elige “Student login” (acceso de estudiantes) y escribe la dirección Forge de tu empresa o su Tenant ID de 6 dígitos.',
        'Inicia sesión con tu correo y contraseña.',
        'En un iPad o teléfono compartido del trabajo, elige “Username & PIN” (usuario y PIN) y escribe el usuario y el PIN de 6 dígitos que te dio tu supervisor.',
        'La primera vez que entras, un recorrido corto te muestra la app. Puedes saltarlo y verlo otra vez con “Take the tour” (hacer el recorrido) al final de la página.',
      ],
      tips: [
        'Tu administrador de formación tiene el Tenant ID. También aparece en la página principal de la consola de administración.',
        'Después de varios intentos fallidos, el acceso se pausa un tiempo. Espera e inténtalo de nuevo, o habla con tu supervisor.',
      ],
    },
  },
  {
    slug: 'reset-password-or-pin',
    audience: 'learners',
    minutes: 1,
    en: {
      title: 'Reset your password or PIN',
      summary: 'Get back in when you forget your password or the PIN for a shared device.',
      steps: [
        'On your company’s sign-in page, choose Forgot password?',
        'Enter the email on your account. If the account exists, a reset link arrives in a few minutes.',
        'Open the link and choose a new password of at least 8 characters.',
        'Forgot your PIN? PINs can’t be reset by email. Ask your supervisor or training admin to reset it from the Members page.',
      ],
      tips: ['No email after 10 minutes? Check your spam folder, then ask your training admin.'],
    },
    es: {
      title: 'Restablece tu contraseña o PIN',
      summary: 'Vuelve a entrar si olvidaste tu contraseña o el PIN de un dispositivo compartido.',
      steps: [
        'En la página de inicio de sesión de tu empresa, elige “Forgot password?” (¿Olvidaste tu contraseña?).',
        'Escribe el correo de tu cuenta. Si la cuenta existe, el enlace llega en unos minutos.',
        'Abre el enlace y elige una contraseña nueva de al menos 8 caracteres.',
        '¿Olvidaste tu PIN? El PIN no se restablece por correo. Pide a tu supervisor o administrador de formación que lo restablezca desde la página Members.',
      ],
      tips: [
        '¿No llega el correo en 10 minutos? Revisa la carpeta de spam y luego habla con tu administrador de formación.',
      ],
    },
  },
  {
    slug: 'take-a-course',
    audience: 'learners',
    minutes: 2,
    en: {
      title: 'Take a course and pass the quiz',
      summary: 'Find your assigned training, work through the lessons and finish on time.',
      steps: [
        'Open Home. Your assigned courses are there, with their due dates.',
        'Choose a course, then start the first lesson. Lessons can have slides, narration, video, activities and knowledge checks.',
        'At the end of a lesson, choose Mark as complete to move on.',
        'Take the quiz when you reach it. Quizzes are graded online, so you need a connection for them.',
        'When every lesson is done and the quiz is passed, the course counts as complete in your training record.',
      ],
      tips: [
        'Use Courses to see everything you can take, not just what’s assigned.',
        'Some certifications expire. About 30 days before, the course opens again as a refresher and you get an email.',
      ],
    },
    es: {
      title: 'Toma un curso y aprueba el examen',
      summary: 'Encuentra tu formación asignada, avanza por las lecciones y termina a tiempo.',
      steps: [
        'Abre Home (Inicio). Ahí están tus cursos asignados, con sus fechas límite.',
        'Elige un curso y empieza la primera lección. Las lecciones pueden tener diapositivas, narración, video, actividades y preguntas de repaso.',
        'Al final de cada lección, elige “Mark as complete” (marcar como completada) para seguir.',
        'Haz el examen cuando llegues a él. Los exámenes se califican en línea, así que necesitas conexión.',
        'Cuando terminas todas las lecciones y apruebas el examen, el curso queda completo en tu registro de formación.',
      ],
      tips: [
        'En Courses (Cursos) ves todo lo que puedes tomar, no solo lo asignado.',
        'Algunas certificaciones vencen. Unos 30 días antes, el curso se abre otra vez como repaso y recibes un correo.',
      ],
    },
  },
  {
    slug: 'forklift-simulator',
    audience: 'learners',
    minutes: 2,
    en: {
      title: 'Use the forklift simulator',
      summary:
        'Practice driving, lifting and parking safely in the browser before you touch a real truck.',
      steps: [
        'Open the simulator lesson in your forklift course.',
        'On a laptop, drive with the keyboard. On a tablet or phone, use the on-screen touch controls.',
        'Follow the on-screen instructions for each task, such as checking the truck, traveling, lifting and placing a load.',
        'If your device can’t run the simulator, the lesson shows a slide version that covers the same steps.',
      ],
      tips: [
        'The simulator works best on a laptop or tablet. Turn your phone sideways for more room.',
        'Passing the simulator does not certify you. Your company still does a practical evaluation on a real truck.',
      ],
    },
    es: {
      title: 'Usa el simulador de montacargas',
      summary:
        'Practica manejar, levantar y estacionar con seguridad en el navegador antes de usar un montacargas real.',
      steps: [
        'Abre la lección del simulador en tu curso de montacargas.',
        'En una computadora, maneja con el teclado. En una tableta o teléfono, usa los controles táctiles en pantalla.',
        'Sigue las instrucciones en pantalla de cada tarea, como revisar el montacargas, desplazarte, levantar y colocar una carga.',
        'Si tu dispositivo no puede abrir el simulador, la lección muestra una versión con diapositivas que cubre los mismos pasos.',
      ],
      tips: [
        'El simulador funciona mejor en una computadora o tableta. Gira el teléfono de lado para tener más espacio.',
        'Aprobar el simulador no te certifica. Tu empresa igual hace una evaluación práctica en un montacargas real.',
      ],
    },
  },
  {
    slug: 'ask-otis',
    audience: 'learners',
    minutes: 1,
    en: {
      title: 'Ask Otis when you’re stuck',
      summary: 'Get a quick, plain answer about your course from Otis, the Forge AI coach.',
      steps: [
        'In a lesson, open Otis and type your question, for example “How far can I raise the forks when traveling?”',
        'Otis answers from your company’s own course and documents.',
        'If an answer didn’t help, mark it unhelpful. Your instructor reviews those and improves the answers.',
      ],
      tips: [
        'Otis helps you learn. For anything unsafe on the floor right now, stop and tell your supervisor.',
      ],
    },
    es: {
      title: 'Pregúntale a Otis cuando te atores',
      summary:
        'Recibe una respuesta rápida y clara sobre tu curso de Otis, el coach con IA de Forge.',
      steps: [
        'En una lección, abre Otis y escribe tu pregunta, por ejemplo “¿Qué tan alto puedo llevar las horquillas al desplazarme?”',
        'Otis responde con el curso y los documentos de tu propia empresa.',
        'Si una respuesta no te ayudó, márcala como poco útil. Tu instructor revisa esas respuestas y las mejora.',
      ],
      tips: [
        'Otis te ayuda a aprender. Si ves algo inseguro en el piso ahora mismo, detente y avisa a tu supervisor.',
      ],
    },
  },
  {
    slug: 'join-a-live-class',
    audience: 'learners',
    minutes: 2,
    en: {
      title: 'Join a live class',
      summary:
        'Take part in a live Forge Engage class: hunts, polls, huddles and your crew’s score.',
      steps: [
        'Open Engage and choose the classroom your instructor named, then join.',
        'You join with your microphone and camera off. Turn them on with the controls when you need them.',
        'If you can’t hear anything, choose Enable classroom audio.',
        'Answer Threat Hunts and polls when they open. Your first answer counts.',
        'Use Raise hand to ask a question, and write your crew’s huddle notes when the huddle starts.',
        'Choose Leave classroom when the class ends.',
      ],
      tips: [
        'Stay connected: attendance counts the minutes you are actually in the class.',
        'You only see your own crew’s members and points.',
      ],
    },
    es: {
      title: 'Únete a una clase en vivo',
      summary:
        'Participa en una clase en vivo de Forge Engage: búsquedas de riesgos, encuestas, reuniones de equipo y los puntos de tu equipo.',
      steps: [
        'Abre Engage, elige el salón que indicó tu instructor y únete.',
        'Entras con el micrófono y la cámara apagados. Enciéndelos con los controles cuando los necesites.',
        'Si no oyes nada, elige “Enable classroom audio” (activar audio del salón).',
        'Responde las “Threat Hunts” (búsquedas de riesgos) y encuestas cuando se abran. Cuenta tu primera respuesta.',
        'Usa “Raise hand” (levantar la mano) para preguntar y escribe las notas de tu equipo cuando empiece la reunión de equipo.',
        'Elige “Leave classroom” (salir del salón) cuando termine la clase.',
      ],
      tips: [
        'Mantente conectado: la asistencia cuenta los minutos que realmente estás en la clase.',
        'Solo ves a los miembros y los puntos de tu propio equipo.',
      ],
    },
  },
  {
    slug: 'shared-devices-and-offline',
    audience: 'learners',
    minutes: 2,
    en: {
      title: 'Use a shared iPad or train without Wi-Fi',
      summary: 'Train on a shared work device, and keep going where the signal drops.',
      steps: [
        'Open the Soteria Forge app and enter your company’s 6-digit Tenant ID.',
        'Choose Username & PIN, then type your own username and PIN.',
        'Open the lessons you need while you still have a connection, so they are saved on the device.',
        'Lessons you mark complete offline wait on the device. A banner shows how many are waiting, and they send on their own when you’re back online.',
        'When you’re done, choose Sign out at the top of the screen so the next person starts fresh.',
      ],
      tips: [
        'Quizzes need a connection, because they are graded online.',
        'Never share your PIN. Each person signs in as themselves so their record is right.',
      ],
    },
    es: {
      title: 'Usa un iPad compartido o entrena sin Wi-Fi',
      summary:
        'Entrena en un dispositivo compartido del trabajo y sigue avanzando donde falla la señal.',
      steps: [
        'Abre la app Soteria Forge y escribe el Tenant ID de 6 dígitos de tu empresa.',
        'Elige “Username & PIN” (usuario y PIN) y escribe tu propio usuario y PIN.',
        'Abre las lecciones que necesitas mientras tienes conexión, para que queden guardadas en el dispositivo.',
        'Las lecciones que marcas como completadas sin conexión esperan en el dispositivo. Un aviso muestra cuántas faltan y se envían solas cuando vuelves a tener conexión.',
        'Al terminar, toca “Cerrar sesión” (Sign out) en la parte de arriba para que la siguiente persona empiece desde cero.',
      ],
      tips: [
        'Los exámenes necesitan conexión porque se califican en línea.',
        'Nunca compartas tu PIN. Cada persona entra con su propia cuenta para que su registro sea correcto.',
      ],
    },
  },
  {
    slug: 'profile-and-progress',
    audience: 'learners',
    minutes: 1,
    en: {
      title: 'Set up your profile and track progress',
      summary: 'Pick an avatar or photo, and see your streak, XP and crew standing.',
      steps: [
        'Choose your avatar at the top of the screen to open Profile.',
        'Pick one of the industrial avatars, or upload a photo of yourself.',
        'Open Progress to see your XP, badges and how your crew is doing.',
        'Your day streak in the top bar grows each day you complete training.',
      ],
    },
    es: {
      title: 'Configura tu perfil y sigue tu progreso',
      summary: 'Elige un avatar o una foto, y mira tu racha, tus XP y la posición de tu equipo.',
      steps: [
        'Toca tu avatar en la parte de arriba para abrir Profile (perfil).',
        'Elige uno de los avatares industriales o sube una foto tuya.',
        'Abre Progress (progreso) para ver tus XP, insignias y cómo va tu equipo.',
        'Tu racha de días en la barra superior crece cada día que completas formación.',
      ],
    },
  },

  // ── Training admins ───────────────────────────────────────────────────────
  {
    slug: 'admin-first-week',
    audience: 'admins',
    minutes: 3,
    en: {
      title: 'Your first week as a training admin',
      summary:
        'The order that gets your company trained fastest, from branding to the first report.',
      steps: [
        'Sign in to the admin console from the link in your welcome email. A short tour shows you around the first time.',
        'Turn on two-step sign-in under Security. Admin accounts need it.',
        'Open Branding and add your logo and colors, so learners see your company.',
        'Note your 6-digit Tenant ID on the console home page. Shared devices and Student login use it.',
        'Set up the Training matrix: add your positions and the courses each one needs.',
        'Add your people on Members, give each a position, and invite them.',
        'After a week, open Analytics to see who is on track and who may need a check-in.',
      ],
      tips: [
        'Your 90-day trial includes setup help. Send a request any time and we’ll walk through it with you.',
      ],
    },
    es: {
      title: 'Tu primera semana como administrador de formación',
      summary:
        'El orden que capacita a tu empresa más rápido, desde la marca hasta el primer informe.',
      steps: [
        'Entra a la consola de administración con el enlace de tu correo de bienvenida. La primera vez, un recorrido corto te la muestra.',
        'Activa el inicio de sesión en dos pasos en Security (seguridad). Las cuentas de administrador lo necesitan.',
        'Abre Branding (marca) y agrega tu logotipo y colores, para que los estudiantes vean tu empresa.',
        'Anota tu Tenant ID de 6 dígitos que aparece en la página principal de la consola. Lo usan los dispositivos compartidos y el acceso de estudiantes.',
        'Configura la Training matrix (matriz de formación): agrega tus puestos y los cursos que necesita cada uno.',
        'Agrega a tu gente en Members (miembros), dale un puesto a cada persona e invítala.',
        'Después de una semana, abre Analytics (analítica) para ver quién va al día y quién podría necesitar seguimiento.',
      ],
      tips: [
        'Tu prueba de 90 días incluye ayuda para la configuración. Envía una solicitud cuando quieras y lo revisamos contigo.',
      ],
    },
  },
  {
    slug: 'add-people-and-pins',
    audience: 'admins',
    minutes: 2,
    en: {
      title: 'Invite people and set up PINs for shared devices',
      summary: 'Add learners by email, or give floor workers a username and PIN.',
      steps: [
        'Open Members in the admin console.',
        'Under Invite Member, enter the person’s email, pick a role and choose Invite. They get an email to set a password.',
        'For workers without email who use a shared device, choose Give PIN on their row. Share the PIN with them in person.',
        'If someone forgets their PIN, choose Reset PIN. To stop PIN sign-in, choose Turn off PIN.',
        'Give each person a position in the Training matrix so their training is assigned for them.',
      ],
      tips: [
        'Roles: learners take training, instructors also run classes and evaluations, training admins manage everything for your company.',
        'Every role change is recorded in the Audit log.',
      ],
    },
    es: {
      title: 'Invita personas y configura PIN para dispositivos compartidos',
      summary:
        'Agrega estudiantes por correo o dale a los trabajadores de piso un usuario y un PIN.',
      steps: [
        'Abre Members (miembros) en la consola de administración.',
        'En “Invite Member” (invitar miembro), escribe el correo de la persona, elige un rol y toca “Invite”. Recibirá un correo para crear su contraseña.',
        'Para trabajadores sin correo que usan un dispositivo compartido, toca “Give PIN” (dar PIN) en su fila. Entrégale el PIN en persona.',
        'Si alguien olvida su PIN, toca “Reset PIN” (restablecer PIN). Para quitar el acceso con PIN, toca “Turn off PIN”.',
        'Asigna un puesto a cada persona en la Training matrix para que su formación se asigne sola.',
      ],
      tips: [
        'Roles: los estudiantes toman formación, los instructores además dan clases y evaluaciones, y los administradores de formación gestionan todo para tu empresa.',
        'Cada cambio de rol queda registrado en el Audit log (registro de auditoría).',
      ],
    },
  },
  {
    slug: 'training-matrix',
    audience: 'admins',
    minutes: 3,
    en: {
      title: 'Assign training automatically with the training matrix',
      summary: 'Map positions to required courses so new hires and refreshers are handled for you.',
      steps: [
        'Open Training matrix and choose Add a position, for example “Forklift operator”.',
        'For each position, pick the courses it requires and set when each unlocks and how many days people have to finish.',
        'Set a refresher period for certifications that expire, for example 36 months.',
        'On each employee, set their supervisor, hire date and positions, then choose Save and load training.',
        'Forge enrolls them right away and sends reminders before and after the due date.',
      ],
      tips: [
        'About 30 days before a certification expires, the course reopens as a refresher and the employee gets an email.',
        'Need a retake sooner? Choose Start retake on the employee.',
        'Removing a requirement withdraws training that was never started. Finished training stays on the record, marked “Not required”.',
      ],
    },
    es: {
      title: 'Asigna formación automáticamente con la matriz de formación',
      summary:
        'Relaciona puestos con cursos obligatorios para que las nuevas contrataciones y los repasos se gestionen solos.',
      steps: [
        'Abre Training matrix y toca “Add a position” (agregar puesto), por ejemplo “Operador de montacargas”.',
        'Para cada puesto, elige los cursos obligatorios y define cuándo se desbloquea cada uno y cuántos días hay para terminarlo.',
        'Define un periodo de repaso para las certificaciones que vencen, por ejemplo 36 meses.',
        'En cada empleado, indica su supervisor, fecha de contratación y puestos, y toca “Save and load training” (guardar y cargar formación).',
        'Forge lo inscribe de inmediato y envía recordatorios antes y después de la fecha límite.',
      ],
      tips: [
        'Unos 30 días antes de que venza una certificación, el curso se reabre como repaso y el empleado recibe un correo.',
        '¿Necesitas repetirlo antes? Toca “Start retake” (iniciar repetición) en el empleado.',
        'Quitar un requisito retira la formación que no se empezó. La formación terminada queda en el registro, marcada como “Not required” (no requerida).',
      ],
    },
  },
  {
    slug: 'build-or-import-a-course',
    audience: 'admins',
    minutes: 2,
    en: {
      title: 'Build a course or import a SCORM package',
      summary: 'Create your own slide course, or bring in training you already have.',
      steps: [
        'Open Courses and choose New Course. Give it a title and description.',
        'Add lessons, then build slides with text, pictures, narration, video, quizzes and activities.',
        'Choose Publish when it’s ready. Only published courses reach learners.',
        'To bring in existing training, open SCORM and xAPI and choose Upload package.',
        'Add the course to positions in the Training matrix, so the right people get it.',
      ],
      tips: [
        'Upload your own procedures under AI Knowledge Base so Otis can answer from them.',
        'Choose Unpublish to take a course down without losing anyone’s progress.',
      ],
    },
    es: {
      title: 'Crea un curso o importa un paquete SCORM',
      summary: 'Crea tu propio curso con diapositivas o trae la formación que ya tienes.',
      steps: [
        'Abre Courses (cursos) y toca “New Course” (nuevo curso). Ponle título y descripción.',
        'Agrega lecciones y crea diapositivas con texto, imágenes, narración, video, exámenes y actividades.',
        'Toca “Publish” (publicar) cuando esté listo. Solo los cursos publicados llegan a los estudiantes.',
        'Para traer formación existente, abre “SCORM and xAPI” y toca “Upload package” (subir paquete).',
        'Agrega el curso a los puestos en la Training matrix, para que lo reciban las personas correctas.',
      ],
      tips: [
        'Sube tus propios procedimientos en “AI Knowledge Base” (base de conocimiento) para que Otis responda con ellos.',
        'Toca “Unpublish” (despublicar) para retirar un curso sin perder el progreso de nadie.',
      ],
    },
  },
  {
    slug: 'reports-and-certificates',
    audience: 'admins',
    minutes: 2,
    en: {
      title: 'Run compliance reports and download certificates',
      summary: 'Show auditors and leaders who is trained, and print certificates in one go.',
      steps: [
        'Open Compliance & competency report.',
        'Pick the period, and a course if you want just one.',
        'Download the report as PDF or PowerPoint. It breaks results down by position and supervisor.',
        'Choose Certificates (PDF) to get every certificate earned in that period, one page each.',
        'For a full trail of who changed what, open Audit log and export it.',
      ],
    },
    es: {
      title: 'Genera informes de cumplimiento y descarga certificados',
      summary:
        'Muestra a auditores y líderes quién está capacitado e imprime los certificados de una vez.',
      steps: [
        'Abre “Compliance & competency report” (informe de cumplimiento y competencia).',
        'Elige el periodo y, si quieres, un solo curso.',
        'Descarga el informe en PDF o PowerPoint. Muestra los resultados por puesto y por supervisor.',
        'Toca “Certificates (PDF)” para obtener todos los certificados obtenidos en ese periodo, uno por página.',
        'Para ver quién cambió qué, abre Audit log (registro de auditoría) y expórtalo.',
      ],
    },
  },
  {
    slug: 'security-and-access-review',
    audience: 'admins',
    minutes: 2,
    en: {
      title: 'Turn on two-step sign-in and review access',
      summary: 'Protect admin accounts and check each quarter who holds admin rights.',
      steps: [
        'Open Security from the console home page or the Security link at the top.',
        'Scan the QR code with an authenticator app and enter the code it shows.',
        'Save your recovery codes somewhere safe. Each one works once if you lose your phone.',
        'Each quarter, open Access review. It flags accounts without two-step sign-in or recent sign-ins.',
        'Remove rights people no longer need, then sign off the review.',
      ],
      tips: ['Security also lists your active sessions, so you can sign out a lost device.'],
    },
    es: {
      title: 'Activa el inicio de sesión en dos pasos y revisa los accesos',
      summary:
        'Protege las cuentas de administrador y revisa cada trimestre quién tiene permisos de administrador.',
      steps: [
        'Abre Security (seguridad) desde la página principal de la consola o el enlace Security de la parte de arriba.',
        'Escanea el código QR con una app de autenticación y escribe el código que muestra.',
        'Guarda tus códigos de recuperación en un lugar seguro. Cada uno sirve una vez si pierdes tu teléfono.',
        'Cada trimestre, abre Access review (revisión de accesos). Marca las cuentas sin dos pasos o sin accesos recientes.',
        'Quita los permisos que ya no se necesitan y firma la revisión.',
      ],
      tips: [
        'Security también muestra tus sesiones activas, para que cierres la sesión de un dispositivo perdido.',
      ],
    },
  },

  // ── Instructors ───────────────────────────────────────────────────────────
  {
    slug: 'run-a-live-class',
    audience: 'instructors',
    minutes: 3,
    en: {
      title: 'Run a live class in Forge Engage',
      summary: 'Host a timed class with hunts, polls, crew huddles and attendance.',
      steps: [
        'Open Engage in the learner app and create a classroom. Link it to a cohort if only that group should join.',
        'Choose Start session. The block bar runs Teach, Hunt, Huddle, Report and Debrief stages; you move it forward.',
        'Use Start an activity to open a Threat Hunt or a live poll. It closes on its own.',
        'Watch Raised hands. You can lower a hand, mute a microphone or remove someone. Moderation is recorded.',
        'Share your screen to teach. Learners can’t share theirs.',
        'Choose End session when you’re done. Attendance shows each learner’s minutes present, and the debrief heat map shows how each crew did.',
      ],
      tips: [
        'A classroom holds up to 21 people, including instructors.',
        'If your company uses Zoom, the video runs in Zoom and Forge keeps the class controls.',
      ],
    },
    es: {
      title: 'Da una clase en vivo en Forge Engage',
      summary:
        'Dirige una clase con tiempos, búsquedas de riesgos, encuestas, reuniones de equipo y asistencia.',
      steps: [
        'Abre Engage en la app de estudiantes y crea un salón. Vincúlalo a un grupo (cohort) si solo ese grupo debe entrar.',
        'Toca “Start session” (iniciar sesión). La barra de bloques recorre las etapas Teach, Hunt, Huddle, Report y Debrief (enseñar, buscar, reunirse, reportar y cerrar); tú la avanzas.',
        'Usa “Start an activity” (iniciar actividad) para abrir una Threat Hunt o una encuesta en vivo. Se cierra sola.',
        'Mira “Raised hands” (manos levantadas). Puedes bajar una mano, silenciar un micrófono o sacar a alguien. La moderación queda registrada.',
        'Comparte tu pantalla para enseñar. Los estudiantes no pueden compartir la suya.',
        'Toca “End session” (terminar sesión) al final. La asistencia muestra los minutos de cada estudiante y el mapa de calor muestra cómo le fue a cada equipo.',
      ],
      tips: [
        'Un salón admite hasta 21 personas, incluidos los instructores.',
        'Si tu empresa usa Zoom, el video corre en Zoom y Forge conserva los controles de la clase.',
      ],
    },
  },
  {
    slug: 'practical-evaluation',
    audience: 'instructors',
    minutes: 2,
    en: {
      title: 'Record a practical forklift evaluation',
      summary: 'Evaluate an operator on a real truck from your phone and keep the record in Forge.',
      steps: [
        'Open Practical evaluations in the admin console on your phone or tablet.',
        'Choose New evaluation and pick the operator and the truck type.',
        'Watch the operator work and record what you saw on each of the nine skills.',
        'Choose Review and record to check your answers and save the evaluation.',
        'If something needs fixing, record a correction instead of editing the original.',
      ],
      tips: [
        'Your organization certifies the operator. Forge keeps the record and shows it in reports.',
      ],
    },
    es: {
      title: 'Registra una evaluación práctica de montacargas',
      summary:
        'Evalúa a un operador en un montacargas real desde tu teléfono y guarda el registro en Forge.',
      steps: [
        'Abre “Practical evaluations” (evaluaciones prácticas) en la consola de administración desde tu teléfono o tableta.',
        'Toca “New evaluation” (nueva evaluación) y elige al operador y el tipo de montacargas.',
        'Observa al operador trabajar y registra lo que viste en cada una de las nueve habilidades.',
        'Toca “Review and record” (revisar y registrar) para comprobar tus respuestas y guardar la evaluación.',
        'Si hay que corregir algo, registra una corrección en vez de editar el original.',
      ],
      tips: [
        'Tu organización certifica al operador. Forge guarda el registro y lo muestra en los informes.',
      ],
    },
  },
  {
    slug: 'keep-otis-accurate',
    audience: 'instructors',
    minutes: 2,
    en: {
      title: 'Keep Otis’s answers accurate',
      summary: 'Feed Otis your own procedures and fix answers learners flagged.',
      steps: [
        'Open AI Knowledge Base and upload your site procedures, SOPs and policies.',
        'Open Coach review to see answers learners marked unhelpful or that Otis couldn’t answer.',
        'Read each one. Where the answer was wrong or missing, add or update the document it should come from.',
        'Check back each week. Fewer items in Coach review means Otis is doing its job.',
      ],
    },
    es: {
      title: 'Mantén precisas las respuestas de Otis',
      summary:
        'Dale a Otis tus propios procedimientos y corrige las respuestas que marcaron los estudiantes.',
      steps: [
        'Abre “AI Knowledge Base” (base de conocimiento) y sube los procedimientos, POE y políticas de tu sitio.',
        'Abre “Coach review” (revisión del coach) para ver las respuestas que los estudiantes marcaron como poco útiles o que Otis no pudo responder.',
        'Lee cada una. Si la respuesta estaba mal o faltaba, agrega o actualiza el documento de donde debería salir.',
        'Revísalo cada semana. Menos pendientes en Coach review significa que Otis está haciendo bien su trabajo.',
      ],
    },
  },
];

export function findArticle(slug: string): HelpArticle | undefined {
  return HELP_ARTICLES.find((a) => a.slug === slug);
}

/** Router link to the help center (no slug) or an article, in a language. */
export function helpLink(lang: HelpLang, slug?: string): string[] {
  const base = lang === 'es' ? ['/support/help', 'es'] : ['/support/help'];
  return slug ? [...base, slug] : base;
}

export function asHelpLang(value: string | null | undefined): HelpLang {
  return value === 'es' ? 'es' : 'en';
}

/** Lower-case, accent-free text for matching "pin", "contraseña" or "contrasena" alike. */
function fold(text: string): string {
  return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
}

/**
 * Articles matching every word of `query` (in the chosen language) and the audience.
 * Title matches come first.
 */
export function searchArticles(
  query: string,
  lang: HelpLang,
  audience: HelpAudience | null = null,
): HelpArticle[] {
  const words = fold(query).split(/\s+/).filter(Boolean);
  const pool = HELP_ARTICLES.filter((a) => !audience || a.audience === audience);
  if (!words.length) return [...pool];
  const scored: { article: HelpArticle; score: number }[] = [];
  for (const article of pool) {
    const t = article[lang];
    const title = fold(t.title);
    const body = fold([t.summary, ...t.steps, ...(t.tips ?? [])].join(' '));
    if (!words.every((w) => title.includes(w) || body.includes(w))) continue;
    scored.push({ article, score: words.filter((w) => title.includes(w)).length });
  }
  return scored.sort((a, b) => b.score - a.score).map((s) => s.article);
}
