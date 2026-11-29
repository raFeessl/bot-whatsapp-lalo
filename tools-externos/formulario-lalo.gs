// Crea el formulario "Datos para contrataciones de Lalo Hernández" (Google Forms).
function crearFormularioLalo() {
  var form = FormApp.create('Datos para contrataciones de Lalo Hernández');
  form.setDescription(
    'Hola, Lalo. Con estas respuestas terminamos tu web (lalohernandez.com) y preparamos al asistente de WhatsApp que atenderá a quienes te quieran contratar.\n\n' +
    'Toma unos 15 minutos. Puedes contestar desde el celular, dejar en blanco lo que no sepas y editar tus respuestas después con el enlace que te llega al terminar.\n\n' +
    'Tus tarifas mínimas son confidenciales: el asistente nunca las dirá a un cliente. Ninguna fecha ni precio se confirma sin tu aprobación.');
  form.setProgressBar(true);
  form.setAllowResponseEdits(true);
  form.setCollectEmail(false);
  form.setConfirmationMessage('¡Gracias, Lalo! Rafael ya puede ver tus respuestas. Si quieres cambiar algo, usa el enlace "Editar respuesta".');

  function corta(titulo, ayuda) { var i = form.addTextItem().setTitle(titulo); if (ayuda) i.setHelpText(ayuda); return i; }
  function larga(titulo, ayuda) { var i = form.addParagraphTextItem().setTitle(titulo); if (ayuda) i.setHelpText(ayuda); return i; }
  function opcion(titulo, opciones, ayuda, otro) { var i = form.addMultipleChoiceItem().setTitle(titulo).setChoiceValues(opciones); if (ayuda) i.setHelpText(ayuda); if (otro) i.showOtherOption(true); return i; }
  function varias(titulo, opciones, ayuda, otro) { var i = form.addCheckboxItem().setTitle(titulo).setChoiceValues(opciones); if (ayuda) i.setHelpText(ayuda); if (otro) i.showOtherOption(true); return i; }
  function seccion(titulo, ayuda) { var i = form.addPageBreakItem().setTitle(titulo); if (ayuda) i.setHelpText(ayuda); return i; }

  // 1. Contacto
  form.addSectionHeaderItem().setTitle('1. Contacto y presentación');
  corta('Nombre artístico como debe aparecer', 'Ejemplo: Lalo Hernández').setRequired(true);
  corta('Nombre legal para contratos y facturas', 'Solo uso interno.');
  corta('Correo de contrataciones (se publica en la web)');
  corta('WhatsApp para recibir avisos del asistente', 'Solo tú apruebas las contrataciones: a este número te llegarán las solicitudes.');
  corta('Ciudad base', 'Ejemplo: CDMX');
  larga('Bio corta (2 o 3 líneas)', 'Para redes y para el saludo del asistente.');
  larga('Bio larga (1 a 3 párrafos)', 'Trayectoria, influencias, discos, foros importantes.');
  larga('Logros y foros destacados que se pueden mencionar', 'Solo lo que se pueda comprobar.');
  varias('¿En qué formatos tocas?', ['Solo voz y guitarra', 'Dúo', 'Trío', 'Banda completa'], null, true);
  opcion('¿Tocas covers además de tus canciones?', ['Sí', 'No', 'Solo algunos'], 'Si son algunos, dinos cuáles en la siguiente pregunta.');
  larga('Covers que sí tocas (si aplica)');
  varias('Idiomas en que puedes atender', ['Español', 'Inglés', 'Portugués'], null, true);

  // 2. Tarifas
  seccion('2. Tarifas', 'Escribe el caché de lista en pesos (MXN) para cada tipo de evento, con formato y duración. Ejemplo: "Solo: $8,000, 60 min · Dúo: $12,000, 90 min". Si no haces ese tipo de evento, escribe "No".');
  larga('Boda o fiesta privada');
  larga('Evento corporativo');
  larga('Bar, foro o cafetería', '¿Cobras caché fijo, porcentaje de taquilla o ambos?');
  larga('Teatro o auditorio');
  larga('Festival');
  larga('Evento cultural, de gobierno o universidad', '¿Requiere factura o registro de proveedor?');
  larga('Serenata o show íntimo');
  larga('Concierto en casa');
  larga('Evento benéfico', '¿Aceptas tocar sin caché o con caché reducido?');
  larga('Show en línea o grabación');
  corta('Hora o set adicional (MXN)');
  opcion('¿Tus precios incluyen IVA?', ['Sí', 'No', 'No facturo']);

  // 3. Mínimos (confidencial)
  seccion('3. Mínimos (confidencial)', 'El asistente nunca dirá estos montos. Solo los usa para saber si una oferta llega a tu mínimo; si no llega, te pregunta a ti.');
  larga('Caché mínimo que aceptarías por tipo de evento (MXN)', 'Ejemplo: "Boda: $10,000 · Bar: $3,000 · Corporativo: $15,000".');
  corta('Descuento máximo que el asistente puede ofrecer sin preguntarte (%)', 'Escribe 0 si prefieres aprobar todo.');

  // 4. Condiciones
  seccion('4. Condiciones');
  opcion('Anticipo para apartar la fecha', ['30 %', '50 %', '100 %', 'Sin anticipo'], null, true);
  opcion('¿Cuándo se paga el resto?', ['El día del evento, antes de tocar', 'Al terminar el evento', 'Una semana antes'], null, true);
  varias('Formas de pago', ['Transferencia', 'Efectivo', 'Depósito', 'Tarjeta'], null, true);
  opcion('¿Emites factura (CFDI)?', ['Sí', 'No', 'Solo si la piden']);
  larga('Política de cancelación', 'Ejemplo: el anticipo no se devuelve si cancelan con menos de 15 días.');
  corta('¿Con cuántos días de anticipación mínimo te pueden contratar?', 'Ejemplo: 7 días');
  corta('Zona donde no cobras viáticos', 'Ejemplo: CDMX y área metropolitana');
  larga('Viáticos fuera de esa zona', 'Transporte, hospedaje, alimentos: ¿quién los cubre y cómo?');
  corta('Horario máximo para tocar', 'Ejemplo: terminar antes de las 2:00');
  larga('Fechas o días que nunca están disponibles');
  larga('Eventos que NO aceptas', 'Ejemplo: eventos políticos.');
  opcion('¿Aceptas canje o promoción en lugar de pago?', ['Sí', 'No', 'Depende del caso']);
  opcion('¿El asistente puede decir tus precios al cliente?', ['Sí, el caché de lista', 'Solo "desde $..."', 'No, siempre lo da una persona']);
  opcion('¿Necesitas contrato firmado?', ['Para todo evento', 'Solo arriba de cierto monto', 'No']);
  larga('¿Algo que el asistente NUNCA debe decir o prometer?');

  // 5. Ficha técnica
  seccion('5. Ficha técnica');
  corta('Enlace a tu ficha técnica (rider), si ya la tienes', 'Un enlace de Drive o Dropbox. Si no la tienes, contesta lo de abajo.');
  larga('Lista de canales por formato', 'Ejemplo: voz, guitarra acústica por DI.');
  larga('Instrumentos que llevas tú');
  larga('Lo que debe poner el lugar (sonido, backline)');
  opcion('¿Llevas sonido propio para eventos chicos?', ['Sí', 'No'], 'Si es sí, ¿para cuántas personas? Dínoslo en "Notas técnicas".');
  corta('Monitoreo que necesitas', 'Ejemplo: 1 monitor de piso o in-ear');
  corta('Tiempo de montaje y prueba de sonido (minutos)');
  larga('Notas técnicas (escenario, luz, camerino, estacionamiento, ingeniero de audio)');
  corta('Contacto técnico (nombre y teléfono)');

  // 6. Fotos y créditos
  seccion('6. Fotos y créditos', 'Necesitamos fotos en alta resolución con permiso del fotógrafo. Puedes pegar un enlace de Drive o mandarlas por WhatsApp a Rafael.');
  larga('Enlace a tus fotos en alta resolución');
  larga('Fotógrafo(a) de cada foto y cómo debe aparecer el crédito', 'Ejemplo: "Foto: Nombre Apellido".');
  opcion('¿Tienes autorización por escrito de los fotógrafos?', ['Sí, de todos', 'De algunos', 'No todavía']);
  opcion('¿Autorizas usar tu imagen en la web, redes, prensa y el asistente de WhatsApp?', ['Sí', 'Sí, con condiciones', 'No']);
  larga('Créditos de "Saudade"', 'Composición, producción, músicos, mezcla, máster, sello. Una línea por persona.');
  corta('Enlace a un video corto tuyo (30 segundos) para la web');

  // 7. Agenda y asistente
  seccion('7. Agenda y asistente de WhatsApp');
  opcion('¿Usas Google Calendar para tus fechas?', ['Sí', 'No', 'Uso otro'], null, false);
  corta('Correo de ese calendario', 'El asistente solo verá si estás libre u ocupado, no los detalles.');
  opcion('¿Aceptas compartir ese calendario como "solo disponibilidad"?', ['Sí', 'No']);
  larga('Fechas ya comprometidas en los próximos 6 meses que no estén en el calendario');
  corta('¿Cuánto tiempo puede quedar apartada una fecha sin anticipo?', 'Ejemplo: 48 horas');
  corta('Horario en que puedes responder aprobaciones', 'Ejemplo: lunes a sábado, 10:00 a 20:00');
  opcion('Tono del asistente', ['Cálido y formal', 'Cercano y relajado', 'Muy breve'], null, true);
  larga('Preguntas que te hacen seguido y cómo las contestas');
  larga('¿Algo más que el asistente deba saber?');

  if (typeof form.setPublished === 'function') { form.setPublished(true); }
  form.setAcceptingResponses(true);

  var ss = SpreadsheetApp.create('Respuestas: datos de contrataciones de Lalo Hernández');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());

  Logger.log('LINK_PUBLICO ' + form.getPublishedUrl());
  Logger.log('LINK_EDITAR ' + form.getEditUrl());
  Logger.log('RESPUESTAS ' + ss.getUrl());
  Logger.log('PREGUNTAS ' + form.getItems().length);
  PropertiesService.getScriptProperties().setProperties({FORM_ID: form.getId(), SS_URL: ss.getUrl()});
  return form;
}

// Al abrir el enlace de la app web (solo Rafael) se crea el formulario una sola vez
// y se muestran los enlaces. Si se abre otra vez, no crea otro.
function doGet() {
  var props = PropertiesService.getScriptProperties();
  var id = props.getProperty('FORM_ID');
  var form = id ? FormApp.openById(id) : crearFormularioLalo();
  var ss = props.getProperty('SS_URL');
  var html = '<meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<div style="font-family:sans-serif;padding:16px;line-height:1.5">' +
    '<h2>Formulario de Lalo listo</h2>' +
    '<p>No se ha compartido con nadie.</p>' +
    '<p><a href="' + form.getPublishedUrl() + '">Ver como lo vería Lalo</a></p>' +
    '<p><a href="' + form.getEditUrl() + '">Editar el formulario</a></p>' +
    '<p><a href="' + ss + '">Hoja de respuestas</a></p>' +
    '<p>Preguntas: ' + form.getItems().length + '</p></div>';
  return HtmlService.createHtmlOutput(html).setTitle('Formulario de Lalo');
}
