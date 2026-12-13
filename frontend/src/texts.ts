// Every text of the page. TypeScript checks that Spanish has the same ones as English.
export const en = {
  // Menu
  decks: "Decks",
  logOut: "Log out",
  language: "Language",
  currency: "Currency",
  legal:
    "Card data and images from Scryfall; recommendation statistics from EDHREC. Not affiliated with either. DeckForge is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.",

  // Log in
  slogan: "Build your Commander deck with every legal card and today's prices.",
  logIn: "Log in",
  createAccount: "Create account",
  userName: "User name",
  email: "Email",
  password: "Password",
  passwordHint: "At least 8 characters.",
  sessionExpired: "Your session expired. Log in again to continue.",
  badUserName: "Use 3 to 30 letters, numbers or underscores.",
  badEmail: "Write a full email address, like ana@example.com.",
  badPassword: "Use at least 8 characters.",
  noUserName: "Write your user name.",
  noPassword: "Write your password.",
  emailRejected: "Check the email address: the server didn't accept it.",
  wrongLogin: "Wrong user name or password.",
  accountExists: "That user name or email already has an account.",

  // Errors
  errorNoServer: "We can't reach the server. Check that it is running and try again.",
  errorBadData: "The server didn't accept that. Check what you typed and try again.",
  errorForbidden: "You don't have permission to do that.",
  errorNotFound: "That doesn't exist, or it isn't yours.",
  errorConflict: "Something changed at the same time. Try again.",
  errorNoDatabase: "The database isn't available right now. Nothing is lost: try again in a minute.",
  errorPage: "Something went wrong on this page. Reload it and try again.",
  errorServer: "The server had a problem. If it happens again, report it with this code: {code}",
  tryAgain: "Try again",

  // Decks
  yourDecks: "Your decks",
  loadingDecks: "Loading your decks…",
  noDecks: "You don't have any decks yet. Choose a commander to start the first one.",
  cardCount: "{count}/{size} cards",

  // Deck editor
  added: "{name} added.",
};

export type TextKey = keyof typeof en;

export const es: Record<TextKey, string> = {
  // Menu
  decks: "Mazos",
  logOut: "Salir",
  language: "Idioma",
  currency: "Moneda",
  legal:
    "Datos e imágenes de las cartas de Scryfall; estadísticas de recomendaciones de EDHREC. Sin relación con ninguno de los dos. DeckForge es contenido de fans no oficial permitido por la Fan Content Policy. Ni aprobado ni respaldado por Wizards. Parte de los materiales son propiedad de Wizards of the Coast. ©Wizards of the Coast LLC.",

  // Log in
  slogan: "Monta tu mazo de Commander con todas las cartas legales y los precios de hoy.",
  logIn: "Entrar",
  createAccount: "Crear cuenta",
  userName: "Usuario",
  email: "Correo",
  password: "Contraseña",
  passwordHint: "Al menos 8 caracteres.",
  sessionExpired: "La sesión ha caducado. Vuelve a entrar para continuar.",
  badUserName: "Usa de 3 a 30 letras sin acentos, números o guiones bajos.",
  badEmail: "Escribe el correo completo, como ana@example.com.",
  badPassword: "Usa al menos 8 caracteres.",
  noUserName: "Escribe tu usuario.",
  noPassword: "Escribe tu contraseña.",
  emailRejected: "Revisa el correo: el servidor no lo ha aceptado.",
  wrongLogin: "Usuario o contraseña incorrectos.",
  accountExists: "Ya hay una cuenta con ese usuario o correo.",

  // Errors
  errorNoServer: "No podemos conectar con el servidor. Comprueba que está en marcha y vuelve a intentarlo.",
  errorBadData: "El servidor no lo ha aceptado. Revisa lo que has escrito y vuelve a intentarlo.",
  errorForbidden: "No tienes permiso para hacer eso.",
  errorNotFound: "No existe, o no es tuyo.",
  errorConflict: "Algo ha cambiado a la vez. Vuelve a intentarlo.",
  errorNoDatabase: "La base de datos no está disponible ahora mismo. No se ha perdido nada: vuelve a intentarlo en un minuto.",
  errorPage: "Algo ha fallado en esta página. Recárgala y vuelve a intentarlo.",
  errorServer: "El servidor ha tenido un problema. Si se repite, avisa con este código: {code}",
  tryAgain: "Reintentar",

  // Decks
  yourDecks: "Tus mazos",
  loadingDecks: "Cargando tus mazos…",
  noDecks: "Todavía no tienes mazos. Elige un comandante para empezar el primero.",
  cardCount: "{count}/{size} cartas",

  // Deck editor
  added: "{name}: añadida.",
};
