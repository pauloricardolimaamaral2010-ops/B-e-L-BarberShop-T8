
// Fallback de imagem sem atributo inline (evita problemas de aspas em strings JS)
document.addEventListener('error', function (e) {
  var t = e.target;
  if (t && t.tagName === 'IMG' && t.getAttribute('data-fallback') !== '1') {
    t.setAttribute('data-fallback', '1');
    t.src = '/static/img/placeholder.png';
  }
}, true);
/* B&L Barbershop — public JS: subtle animations, gallery lightbox, menu */

(function () {
  'use strict';

  function ready(fn) {
    if (document.readyState !== 'loading') fn();
    else document.addEventListener('DOMContentLoaded', fn);
  }

  ready(function () {
    // Subtle reveal on scroll
    var items = document.querySelectorAll('.fade-in');
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) { e.target.classList.add('visible'); io.unobserve(e.target); }
        });
      }, { threshold: 0.08, rootMargin: '0px 0px -40px 0px' });
      items.forEach(function (el) { io.observe(el); });
    } else {
      items.forEach(function (el) { el.classList.add('visible'); });
    }

    // Gallery lightbox
    var galeriaGrid = document.getElementById('galeriaGrid');
    if (galeriaGrid) {
      var lightbox = document.getElementById('lightbox');
      var lightboxImg = document.getElementById('lightboxImg');
      var lightboxCaption = document.getElementById('lightboxCaption');
      function closeLightbox() { lightbox.setAttribute('hidden', ''); }
      galeriaGrid.addEventListener('click', function (e) {
        var item = e.target.closest('.galeria-item');
        if (!item) return;
        var img = item.querySelector('img');
        if (!img) return;
        lightboxImg.src = img.src;
        lightboxCaption.textContent = img.alt || '';
        lightbox.removeAttribute('hidden');
      });
      document.getElementById('lightboxClose').addEventListener('click', closeLightbox);
      lightbox.addEventListener('click', function (e) { if (e.target === lightbox) closeLightbox(); });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeLightbox(); });
    }

    // Mobile menu
    var toggle = document.getElementById('menuToggle');
    if (toggle) {
      toggle.addEventListener('click', function () {
        var menu = document.getElementById('menuPrincipal');
        var open = menu.classList.toggle('menu-open');
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    }

    // Close mobile menu after clicking a link
    document.querySelectorAll('#menuPrincipal a').forEach(function (a) {
      a.addEventListener('click', function () {
        var menu = document.getElementById('menuPrincipal');
        if (menu) menu.classList.remove('menu-open');
      });
    });
  });
})();
