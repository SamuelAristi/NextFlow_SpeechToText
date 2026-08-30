# Wispr Flow: Documento de Referencia Técnica Completo

## TL;DR
- **Wispr Flow** (escrito sin "h"; a menudo confundido con "Whisper Flow") es una app de dictado por voz con IA de la startup Wispr AI (San Francisco) que convierte habla en texto pulido y formateado dentro de casi cualquier aplicación en Mac, Windows, iOS y Android; se activa con un atajo de teclado y promete escribir ~4x más rápido que el tecleo.
- A pesar del nombre, **NO se basa en Whisper de OpenAI**: usa un pipeline en la nube (transcripción alojada en Baseten + un modelo Llama de Meta afinado para limpiar/formatear el texto con latencia p99 <700ms), y en agosto de 2026 presentó Canto, su primer modelo propio de reconocimiento de voz.
- La empresa recaudó **$280M en Serie B a valoración de $2.000M**, anunciada el 17 de agosto de 2026 y revelada en exclusiva por Fortune ("now raised its $280 million Series B, valuing Wispr at $2 billion, Fortune has exclusively learned"), liderada por Menlo Ventures; pero enfrenta críticas reales: procesamiento solo en la nube sin modo offline, un incidente de privacidad por captura de pantallas, quejas de fiabilidad tras el periodo de prueba, y una calificación de 2,7/5 en Trustpilot.

## Key Findings

1. **Qué es**: Herramienta de dictado por voz "system-wide" que reemplaza el teclado. Presionas un hotkey, hablas naturalmente, y aparece texto limpio (sin muletillas, con puntuación y formato) en el campo de texto activo, sea Slack, Gmail, Notion, ChatGPT, Cursor o un IDE.
2. **Problema que resuelve**: Elimina el "impuesto de edición" del dictado tradicional. La gente habla a 120-220 palabras/minuto pero teclea a ~40-80; el dictado nativo transcribe literalmente (incluyendo "um", correcciones a media frase), obligando a limpiar. Flow entrega texto listo para enviar.
3. **Tecnología**: Pipeline en la nube multicapa: ASR (transcripción) + capa LLM (Llama afinado) para limpieza/formateo, con context-awareness que adapta el tono según la app. Nuevo modelo propio Canto (agosto 2026).
4. **Plataformas**: macOS, Windows, iOS (teclado de terceros), Android; no hay soporte Linux. El nuevo Notetaker es solo Mac.
5. **Negocio**: Freemium. Plan gratis (2.000 palabras/semana en desktop), Pro a $15/mes ($12/mes anual = $144/año), Teams y Enterprise.
6. **Privacidad**: Solo en la nube, sin modo offline. Ofrece Privacy Mode (retención cero), HIPAA BAA, SOC 2 Type II e ISO 27001, pero la configuración segura no es la predeterminada para usuarios individuales.

## Details

### 1. Qué es y qué problema resuelve

Wispr Flow (legalmente **Wispr AI, Inc.**) es una aplicación de dictado por voz con IA que convierte habla natural en texto limpio y formateado dentro de cualquier campo de texto. La propuesta central es que, a diferencia del dictado nativo del sistema operativo (Apple Dictation, Windows dictation), Flow no solo transcribe: usa modelos de IA para eliminar muletillas ("um", "uh"), resolver auto-correcciones ("reunámonos a las 5... mejor a las 6"), añadir puntuación y capitalización, formatear listas y adaptar el tono al contexto de la aplicación activa.

El problema que resuelve es la **brecha de velocidad entre hablar y teclear**. La mayoría teclea a 40-80 palabras por minuto pero habla a 120-220. El dictado tradicional captura ese potencial pero introduce el "impuesto de edición": transcribe todo literalmente, incluyendo muletillas y correcciones, obligando al usuario a limpiar el resultado, lo que borra la ventaja de velocidad. Wispr Flow afirma ser "4x más rápido que teclear". Un revisor (Zack Proser) reportó pasar de 90 WPM tecleando a ~179-184 WPM con Flow.

Casos de uso destacados incluyen: escribir prompts a ChatGPT/Claude, responder emails y Slack, tomar notas, escribir código y documentación (con desarrolladores conduciendo múltiples sesiones de Cursor por voz), y **accesibilidad** — Wispr promociona activamente el uso para personas con temblores, artritis, RSI, Parkinson, dislexia, TDAH, tartamudez y discapacidades motrices, con un descuento de accesibilidad del 40% y tarifas especiales para seniors y organizaciones sin fines de lucro.

### 2. Cómo funciona técnicamente

**Flujo de uso**: El usuario instala la app, inicia sesión (Google/email/Apple ID) y concede permisos de accesibilidad. Para dictar, mantiene presionado un hotkey system-wide (por defecto Fn en Mac, o Ctrl+Opt; en Windows una combinación), habla, y suelta. El audio se transmite a los servidores de Wispr, se procesa a través del stack de subprocesadores en la nube, se formatea según el contexto de la aplicación activa, y se pega en el campo de texto activo.

**¿Usa Whisper de OpenAI?** No. A pesar de que "Wispr" suena casi idéntico a "Whisper" (el modelo ASR open-source de OpenAI lanzado en septiembre de 2022 bajo licencia MIT), son cosas distintas. La propia empresa afirma en su página oficial: *"No! And fun fact: we actually predate OpenAI's Whisper."* La colisión de nombres es fuente constante de confusión porque ambos convierten voz en texto y varias apps de la competencia (Voibe, MacWhisper, VoiceInk) sí ejecutan Whisper localmente, mientras Flow procesa en la nube.

**Pipeline de procesamiento (arquitectura antes de Canto)**: Hasta agosto de 2026, Wispr Flow se construyó sobre modelos de voz de terceros; Canto es el primero que la empresa posee. El pipeline documentado:
- **Transcripción (ASR)**: alojada en **Baseten** (infraestructura de hosting de modelos sobre AWS, región us-east-1).
- **Capa de limpieza/formateo (LLM)**: un modelo **Llama de Meta afinado (fine-tuned)** que realiza el post-procesamiento — maneja auto-correcciones, limpia frases inconexas, reconoce nombres del contexto de pantalla, y estructura el texto. Según el caso de estudio oficial de Baseten, todo el pipeline (desde reconocimiento de voz hasta mejora de transcripción basada en Llama) corre end-to-end en **menos de 700 milisegundos a p99** (no p50 ni p90), logrado con el TensorRT-LLM engine builder y el framework Chains de Baseten, requiriendo que el modelo Llama procese 100+ tokens en menos de 250ms.
- **Otros subprocesadores** reportados: OpenAI, Anthropic y Cerebras (para pasos de limpieza/formateo/reescritura de texto), Supabase (autenticación), Sentry (error tracking), PostHog (analítica), Stripe/RevenueCat (pagos).

**Canto (agosto 2026)**: El primer modelo de reconocimiento de voz propio de Wispr, presentado en preview junto con la ronda Serie B. Es un modelo de **2.000 millones de parámetros**, confirmado en prensa (WOWTALE, 18 ago 2026: *"Wispr previewed Canto, its first proprietary speech model, at 2 billion parameters"*). Fue entrenado con datos de uso real y señales de contexto, en lugar de grabaciones limpias de laboratorio. Según el CEO Tanay Kothari en el blog oficial (wisprflow.ai/post/series-b): *"In the hardest conditions, with background noise, wind, heavy accents or music, error rates fall from more than 30% of words to somewhere between 5 and 10%... In the noisiest conditions, Flow's new model cuts word error rate by more than 4x."* Además, el blog afirma: *"Across everyday use, we expect it to reduce the number of dictations you need to edit by 30 to 35%."* **Importante**: estas cifras son afirmaciones de la propia empresa en modo preview, sin verificación independiente. Canto también está diseñado para code-switching (cambio de idioma a media frase, ej. Hinglish), apoyándose en el diccionario personal y los nombres del contexto del usuario. Internamente Wispr se mide contra lo que llama "zero edit rate" (la proporción de lo dicho que vuelve correcto a la primera). El lanzamiento de Canto siguió a varias semanas de quejas de usuarios sobre una caída en la calidad de transcripción (TechCrunch, 17 ago 2026, vía The Next Web: *"several complained about a dip in output quality over recent weeks"*).

**Chief Scientist y Labs**: El científico jefe es **Ariya Rastrow**, miembro fundador del equipo original de Amazon Alexa que posteriormente lideró trabajo de modelos fundacionales multimodales en Meta. Dirige el "Wispr Advanced Interfaces Lab" (que TechCrunch llama informalmente "Wispr Interface Labs").

**Context awareness**: Flow detecta en qué aplicación estás para adaptar el formato y tono de salida (casual para Slack, formal para email/docs, con conciencia de sintaxis para IDEs). Técnicamente esto tuvo dos componentes: lectura de texto de accesibilidad de la ventana activa, y — en versiones tempranas — captura periódica de screenshots de la ventana activa que se subían a la nube (ver sección de privacidad). Ahora son dos controles separados y toggleables.

**Detección de comandos vs dictado (Command Mode)**: Además del modo dictado ("flow"), existe un **Command Mode** (solo planes de pago, activable en Settings → Experimental). El usuario resalta texto, mantiene el atajo de Command Mode (Fn+Ctrl en Mac; Ctrl+Win+Alt en Windows), y da una instrucción por voz en lenguaje natural: "hazlo más formal", "tradúcelo al español", "conviértelo en lista con viñetas", "resume esto". El texto actualizado reemplaza lo resaltado. También funciona como asistente: "busca en Perplexity..." abre Perplexity con la consulta. Incluye la palabra de activación "Hey Flow" para operación manos libres. Se puede bloquear con doble pulsación y cancelar con ESC/Backspace.

### 3. Plataformas soportadas

- **macOS**: primera plataforma, lanzada el 1 de octubre de 2024. Requiere macOS 12 (Monterey) o posterior; Apple Silicon o Intel.
- **Windows**: lanzada en marzo de 2025. Windows 10/11, x64 solamente (sin soporte ARM/Snapdragon). App basada en Electron (fuente de quejas de rendimiento).
- **iOS**: lanzada en junio de 2025, funciona como teclado de terceros. iOS 18.3 o posterior.
- **Android**: beta lanzada en febrero de 2026, usa el Accessibility Service para dictado universal.
- **Linux**: NO soportado (crítica recurrente de desarrolladores).
- **Extensión de navegador**: existe reportada una extensión Chrome/Edge, aunque la vía principal es la app de escritorio.
- **Sincronización**: una suscripción cubre todos los dispositivos; ajustes, diccionario y snippets se sincronizan entre ellos.

### 4. Características principales

- **Auto-edición/auto-formateo ("Auto Edits")**: elimina muletillas, añade puntuación y capitalización, crea párrafos y listas numeradas ("compra 1. manzanas 2. plátanos" → lista formateada), detecta puntuación por pausas y tono.
- **Backtrack (correcciones en tiempo real)**: entiende cuando cambias de opinión a media frase.
- **Multi-idioma**: 100+ idiomas con detección automática y code-switching. Kothari indicó que ~40% de dictados son en inglés y 60% en otros idiomas (español, francés, alemán, holandés, hindi, mandarín entre los top). Whispering (susurro) también funciona.
- **Diccionario personalizado**: aprende tus palabras automáticamente cuando corriges una ortografía; también permite añadir términos manualmente. Los equipos tienen diccionario compartido.
- **Snippets**: atajos de voz para insertar bloques de texto frecuentes (enlaces de calendario, intros, FAQs).
- **Styles**: ajusta el tono según dónde escribes (solo inglés y desktop).
- **Command Mode**: edición de texto y comandos por voz (ver arriba).
- **Características para desarrolladores**: file tagging en Cursor/Windsurf, syntax awareness (camelCase, snake_case, comandos CLI), reconocimiento de jerga dev (Supabase, Cloudflare, Vercel).
- **Colaboración/Team**: diccionario y snippets compartidos, dashboards de uso/adopción.
- **Atajos de teclado**: push-to-talk (mantener) o manos libres (doble pulsación); configurables en Settings → Shortcuts.
- **Notetaker (nuevo, 5 agosto 2026)**: primer producto más allá del dictado. Grabador de reuniones estilo Granola que captura el audio del sistema sin que un bot se una a la llamada; genera transcripciones, resúmenes, action items y permite consultar el historial vía IA. Aprovecha el diccionario personal y los nombres del calendario. Solo Mac, solo inglés, incluido en el plan gratis con límite semanal. Funciona en Zoom, Meet, Teams, Slack huddles, Discord y reuniones presenciales.

### 5. Precisión y velocidad vs competidores

Wispr Flow se comercializa como más preciso que las alternativas. Cifras propias citadas: ~10% de tasa de error vs 27% de OpenAI Whisper y 47% de la transcripción nativa de Apple. Testing independiente sitúa la precisión real en el mundo real cerca de 97,2% en audio estándar en inglés, comparable a otros proveedores STT en la nube.

- **vs Apple Dictation / Windows dictation**: Flow es claramente superior en limpieza y formato; el dictado nativo transcribe literalmente. Apple es gratis y ahora on-device en Macs recientes.
- **vs Superwhisper**: Superwhisper procesa localmente (on-device, mejor privacidad), ofrece elección de modelos y licencia de por vida ($249,99), pero requiere más configuración y su post-procesamiento es menos sofisticado. Flow gana en limpieza IA, cobertura de plataformas (Windows/Android) y onboarding pulido; pierde en privacidad y coste a largo plazo. En audio limpio la precisión es muy cercana; en entornos ruidosos el modelo en la nube de Flow es más robusto.
- **vs Otter.ai / Fireflies / Granola**: estos son notetakers de reuniones más que herramientas de dictado; con Notetaker, Wispr entra directamente a competir con ellos.
- **Latencia**: p99 <700ms según Baseten, pero en la práctica el round-trip a la nube se siente más cerca de 1-2 segundos para muchos usuarios — aceptable para dictado párrafo a párrafo, pero notable si se quiere feedback palabra por palabra.

### 6. Privacidad y seguridad

**Procesamiento en la nube, sin modo offline en ningún plan.** Todo el audio se sube a servidores de Wispr y se procesa mediante subprocesadores (Baseten, OpenAI, Anthropic, Cerebras, AWS us-east-1). Esto es la crítica de privacidad más importante: para trabajo confidencial (NDAs, código propietario, datos médicos/legales), una arquitectura cloud-first es estructuralmente el enfoque equivocado independientemente de la política.

**Privacy Mode (Zero Data Retention)**: cuando está activado, no se almacena nada (audio, transcripciones, ediciones). Pero está **desactivado por defecto** para usuarios individuales (trial y estándar): sin él, Wispr declara que los datos de dictado "pueden usarse para evaluar, entrenar y mejorar los modelos de Flow". Enterprise con ZDR o HIPAA BAA lo tienen activado y bloqueado.

**Certificaciones**: SOC 2 Type II, ISO 27001:2022, HIPAA (con BAA firmable en la app), alineación con ISO/IEC 42001:2023 (gobernanza de IA), GDPR y CCPA. Nota de matiz: hay reportes de que un informe SOC 2 Type II anterior (emitido por Accorp Partners) fue invalidado en marzo de 2026 por preocupaciones de integridad de plataforma (relacionado con las alegaciones sobre la herramienta de auditoría Delve).

**El incidente de las capturas de pantalla (2025-2026)**: La característica de context-awareness capturaba periódicamente screenshots de la ventana activa y los subía a servidores en la nube (incluida infraestructura de IA de terceros) para mejorar el vocabulario. Un usuario de Reddit detectó el tráfico de red no divulgado claramente. La respuesta inicial de Wispr fue **banear al usuario** que lo reportó; después el CTO se disculpó públicamente, restauró la cuenta, y la empresa reelaboró Context Awareness en dos controles separados y toggleables, e hizo que el uso de datos para entrenamiento fuera opt-in. La arquitectura de captura de pantalla en sí no se eliminó del todo. Este episodio dañó la confianza de parte de la base de usuarios profesionales.

### 7. Modelo de negocio y precios

Modelo freemium/suscripción, sin opción de pago único (de por vida):
- **Basic (gratis)**: 2.000 palabras/semana en Mac/Windows, ~1.000/semana en iPhone, ilimitado en Android. Misma precisión que Pro (la transcripción en la nube es idéntica). Incluye prueba de 14 días de Pro sin tarjeta.
- **Pro**: $15/usuario/mes mensual, o $12/mes facturado anualmente ($144/año, 20% descuento). Palabras ilimitadas en todos los dispositivos, Command Mode, soporte prioritario, acceso anticipado, herramientas de equipo.
- **Teams**: ~$12/usuario/mes mensual (~$10 anual), mínimo 3 asientos, con diccionario/snippets compartidos y dashboards.
- **Enterprise**: precio a medida. Añade SOC 2, SSO/SAML, HIPAA y Privacy Mode forzados, dashboards avanzados.
- **Descuentos**: estudiantes obtienen 3 meses gratis + 50% de descuento (≈$6-7,50/mes); nonprofits con descuento; 40% de descuento por accesibilidad para usuarios con discapacidad; tarifas para seniors.

**Público objetivo**: knowledge workers, profesionales, desarrolladores, escritores, creadores de contenido, soporte al cliente, ventas, estudiantes, abogados, líderes de empresa, y usuarios de accesibilidad. La adopción entre fondos de capital de riesgo (todos los tier-one de Silicon Valley usan Flow, según Kothari) impulsó el crecimiento viral.

### 8. Historia de la empresa

- **Fundación**: 2021, en San Francisco, por **Tanay Kothari** (CEO, egresado de Stanford, de origen indio, cuatro veces fundador) y **Sahaj Garg** (CTO, compañero de Stanford). Legalmente Wispr AI, Inc.
- **Idea original (hardware)**: Un wearable no invasivo que permitiría escribir "mudo", capturando señales neuronales/musculares del habla subvocalizada (mouthing) para convertirlas en texto o comandos. Inspiración: JARVIS de Iron Man. Recaudaron una primera ronda (~$4,5-4,6M de NEA y 8VC en 2021) y ~$10M más en 2022. Dedicaron los primeros dos meses solo a definir valores de la empresa.
- **El pivote (mediados de 2024)**: Tras concluir que la tecnología de hardware no era lo bastante fiable/fluida, decidieron soltar el proyecto de hardware y convertir la capa de software que habían construido en una app de dictado standalone. En un sprint de seis semanas lanzaron Wispr Flow.
- **Lanzamientos**: Mac (1 oct 2024, #1 en Product Hunt del día y la semana), Windows (marzo 2025), iOS (junio 2025), Android beta (feb 2026), Notetaker (5 ago 2026).
- **Financiación (rondas principales)**:
  - Seed y siguientes (2021-2022): ~$14,6M para el negocio de hardware.
  - Serie A: $30M liderada por Menlo Ventures (junio 2025).
  - Extensión Serie A: $25M liderada por Notable Capital (noviembre 2025), valoración ~$700M. Total acumulado entonces: $81M.
  - **Serie B: $280M a valoración de $2.000 millones** (17 agosto 2026), liderada por Menlo Ventures, con Notable Capital, NEA, Neo Ventures, 8VC, MVP Ventures (existentes) y nuevos inversores Acrew, Activate, Forerunner, Goodwater, Peak XV, Together Fund y PLUS Capital (confirmados por el blog oficial), además de atletas/figuras culturales (Livvy Dunne, Shaun White, Dak Prescott, Joe Burrow, Klay Thompson, Paul George, Trae Young, etc.). **Total recaudado: $361M.**
- **Escala reportada**: 2,5 millones de descargas; más de 60 mil millones de palabras generadas; uso en más de 10.000 empresas y casi todas las Fortune 500; crecimiento de ingresos de más de 150% en cada uno de los últimos cuatro trimestres (declaración de Wispr), cifra que Menlo Ventures eleva a más de 30x interanual, según The Next Web, 17 ago 2026: *"Wispr says revenue has grown more than 150% in each of the last four quarters. Menlo puts it at over 30 times year on year."* Crecimiento mensual de usuarios del 40-50%. El equipo creció de 18 (junio 2025) a ~50+ personas.
- **Visión**: construir la "Voice OS" / capa de voz debajo de todo el software; expandirse de dictado a reuniones (Notetaker), hardware y nuevas interfaces (Advanced Interfaces Lab).

### 9. Casos de uso y opiniones de usuarios

**Opiniones positivas**: Los reviewers describen Flow como dictado rápido y preciso que funciona en todas las apps y "desaparece en segundo plano". Elogios frecuentes: uso multilingüe y code-switching, limpieza ligera que preserva la voz del usuario, y workflows de desarrollo. En Product Hunt tiene ~4,7-4,9/5 y en la App Store de iOS 4,8/5 sobre 8.500+ valoraciones. Un usuario con temblores por litio (App Store) lo calificó como muy superior al dictado nativo de Apple, destacando su valor de accesibilidad. Testimonios reportan duplicar la velocidad de escritura.

**Opiniones negativas**: 
- **Trustpilot: 2,7/5** (a abril de 2026) — significativamente por debajo de otras apps de dictado, y en fuerte contraste con el 4,8/5 de la App Store (8.500+ valoraciones) y el 4,5/5 de G2 (enterprise). Esta divergencia entre reseñas de consumidor casual y de tienda de apps es en sí misma reveladora del "trust gap" post-pago.
- **Degradación de fiabilidad tras la prueba**: el tema negativo más consistente; usuarios describen que la app "funciona el 60% del tiempo" tras pagar, con caídas de precisión.
- **Uso de recursos**: ~800MB de RAM y ~8% de CPU incluso inactiva (vs ~200-300MB de alternativas ligeras); tiempos de arranque de 8-10 segundos.
- **Windows (Electron)**: reportes de congelar apps objetivo, incluido VS Code.
- **Outage mayo-junio 2026**: problemas de capacidad de servidores causaron mensajes de "tardando más de lo usual" y transcripciones vacías.

### 10. Limitaciones conocidas y críticas

- **Sin modo offline** en ningún plan: cloud-only, requiere conexión a internet siempre; inutilizable en vuelos/entornos desconectados o para datos altamente sensibles.
- **Sin Linux** y (para Notetaker) solo Mac/solo inglés.
- **Precio alto** en la categoría: $144/año mínimo, sin licencia de por vida; competidores con licencia única (Superwhisper $249,99, otros ~$149) resultan más baratos entre el 2º y 3er año.
- **Privacidad**: configuración segura no predeterminada; incidente de screenshots; datos por defecto en el corpus analizable.
- **Fiabilidad y rendimiento**: quejas post-pago, alto uso de recursos, problemas en Windows.
- **No funciona en entornos Citrix/VDI**, lo que lo descarta para parte del mercado profesional.
- **Precisión declarada no verificada independientemente**: las cifras de WER de Canto (30%+ → 5-10%) son afirmaciones propias en preview.
- **Competencia creciente**: Willow, Monologue, Aqua, Superwhisper por un lado; y en el flanco de reuniones Granola, Fireflies, Otter, Read AI. Además, gran tecnológica: Google lanzó una app de dictado gratis, Microsoft sus propios modelos de habla, y OpenAI añadió transcripción/traducción en tiempo real a su API — presión de comoditización cuando el SO incluye dictado gratis.

## Recommendations

1. **Para probar sin riesgo**: Empieza con el plan Basic gratuito (2.000 palabras/semana) más la prueba de 14 días de Pro. Es la forma correcta de verificar si Flow entiende tu acento y funciona en tus apps antes de pagar. **Umbral de decisión**: si dictas más de ~2.000 palabras/semana de forma habitual, el free tier se queda corto y Pro se justifica.
2. **Para individuos que dictan a diario** (desarrolladores, escritores, knowledge workers): Pro anual a $12/mes es el punto óptimo. Si prefieres pago único o dictas ocasionalmente, evalúa alternativas on-device (Superwhisper, Voibe, MacWhisper) que salen más baratas a 2-3 años.
3. **Para trabajo confidencial** (salud, legal, código propietario): NO uses la configuración por defecto. Activa Privacy Mode, desactiva Context Awareness, y si manejas PHI firma el HIPAA BAA (que bloquea Privacy Mode en ON permanentemente). Si el material es genuinamente sensible, considera una herramienta on-device donde el audio nunca salga del dispositivo — la arquitectura, no la política, es la garantía.
4. **Para equipos**: el plan Teams con diccionario compartido aporta valor real (términos técnicos, marcas, acrónimos consistentes). Enterprise si necesitas SSO, SOC 2 y HIPAA/ZDR forzados.
5. **Para Windows**: prueba exhaustivamente durante el trial por los reportes de congelamiento y alto uso de RAM en la versión Electron antes de comprometerte.
6. **Benchmarks que cambiarían la recomendación**: si Canto se despliega ampliamente y benchmarks independientes confirman las cifras de WER, y si Wispr resuelve la fiabilidad post-pago (mejora del Trustpilot por encima de ~4/5), Flow se vuelve una compra más clara. Si necesitas offline o Linux, sigue descartado.

## Caveats

- **Cifras de la empresa vs verificación independiente**: Las tasas de precisión/WER de Canto (de 30%+ a 5-10%), el "4x más rápido que teclear", y el número de 2B parámetros son declaraciones de Wispr (algunas en modo preview) o del CEO en prensa, no benchmarks independientes. La cifra de 2B parámetros está confirmada en prensa (WOWTALE) pero no aparece en el blog oficial.
- **Fuentes con conflicto de interés**: Muchas reseñas detalladas (Spokenly, Voibe, Willow, MetaWhisp, LumeVoice, Mumble, BossAI, Superframeworks) provienen de competidores directos que venden alternativas; sus críticas (especialmente sobre privacidad y coste) pueden estar sesgadas. Las he contrastado con fuentes primarias (blog oficial, docs, Baseten) y prensa tech (TechCrunch, Fortune, The Next Web) donde fue posible.
- **Datos en evolución rápida**: precios, características y estructura de planes cambian con frecuencia (el precio Pro pasó de $19 a $15; Notetaker tiene días de vida al momento de escribir). Verifica siempre wisprflow.ai/pricing para cifras actuales.
- **Incidente de privacidad**: los detalles del incidente de screenshots y la invalidación del SOC 2 provienen en parte de reportes de terceros/competidores y hilos de Reddit; el reconocimiento del CTO y los cambios posteriores están corroborados por múltiples fuentes, pero conviene tratar los detalles más específicos con cautela.
- **Confusión de nombre**: "Whisper Flow"/"WisprFlow" se confunde frecuentemente con Whisper de OpenAI y con otros productos como "Wisprtype" o sitios como whisperai.com; algunas descripciones online de "cómo funciona Wispr Flow" en realidad describen productos distintos basados en Whisper.