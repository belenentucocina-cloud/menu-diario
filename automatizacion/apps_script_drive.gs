// Belén en tu cocina - guarda en Drive los flyers que manda generar_flyer.py
// Este código va en un proyecto propio de script.google.com (aparte del que manda el mail).
// La clave NO se escribe acá: queda en las propiedades del proyecto.
var CARPETA = 'Flyers Belén en tu cocina';

// Ejecutar a mano una sola vez: crea la carpeta y la clave, y las muestra en el registro.
// Si se vuelve a ejecutar, muestra los mismos datos.
function configurar() {
  var props = PropertiesService.getScriptProperties();
  if (!props.getProperty('CARPETA_ID')) {
    props.setProperty('CARPETA_ID', DriveApp.createFolder(CARPETA).getId());
  }
  if (!props.getProperty('CLAVE')) {
    props.setProperty('CLAVE', (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''));
  }
  console.log('Carpeta: ' + DriveApp.getFolderById(props.getProperty('CARPETA_ID')).getUrl());
  console.log('Clave: ' + props.getProperty('CLAVE'));
}

// Recibe {clave, nombre, contenido (PNG en base64)}
function doPost(e) {
  try {
    var props = PropertiesService.getScriptProperties();
    var clave = props.getProperty('CLAVE');
    var datos = JSON.parse(e.postData.contents);
    if (!clave || datos.clave !== clave) return responder_({ ok: false, error: 'clave incorrecta' });
    if (!/^flyer_\d{4}-\d{2}-\d{2}\.png$/.test(datos.nombre)) return responder_({ ok: false, error: 'nombre no válido' });

    var lock = LockService.getScriptLock();
    lock.waitLock(30000);
    try {
      var carpeta = DriveApp.getFolderById(props.getProperty('CARPETA_ID'));
      var anteriores = [];
      var it = carpeta.getFilesByName(datos.nombre);
      while (it.hasNext()) anteriores.push(it.next());
      // Primero se guarda el nuevo y recién después se manda el anterior a la papelera
      var bytes = Utilities.base64Decode(datos.contenido);
      var archivo = carpeta.createFile(Utilities.newBlob(bytes, 'image/png', datos.nombre));
      anteriores.forEach(function (a) { a.setTrashed(true); });
      return responder_({ ok: true, url: archivo.getUrl() });
    } finally {
      lock.releaseLock();
    }
  } catch (err) {
    return responder_({ ok: false, error: String(err) });
  }
}

function responder_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
