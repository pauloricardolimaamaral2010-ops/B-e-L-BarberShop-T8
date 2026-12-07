
// Fallback de imagem sem atributo inline (evita problemas de aspas em strings JS)
document.addEventListener('error', function (e) {
  var t = e.target;
  if (t && t.tagName === 'IMG' && t.getAttribute('data-fallback') !== '1') {
    t.setAttribute('data-fallback', '1');
    t.src = '/static/img/placeholder.png';
  }
}, true);
/* Login page: focus password field */
document.addEventListener('DOMContentLoaded', function () {
  var input = document.getElementById('senhaInput');
  if (input) input.focus();
});
