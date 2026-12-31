// Lightweight accessible navigation controller for the dedicated search page.
document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.getElementById('menuToggle');
  const nav = document.getElementById('mainNav');
  if (!toggle || !nav) return;

  const closeMenu = () => {
    nav.classList.remove('active');
    toggle.textContent = '☰';
    toggle.setAttribute('aria-expanded', 'false');
  };

  toggle.type = 'button';
  toggle.setAttribute('aria-controls', 'mainNav');
  toggle.setAttribute('aria-expanded', 'false');
  toggle.addEventListener('click', event => {
    event.stopPropagation();
    const open = nav.classList.toggle('active');
    toggle.textContent = open ? '✕' : '☰';
    toggle.setAttribute('aria-expanded', String(open));
  });

  nav.querySelectorAll('a').forEach(link => link.addEventListener('click', closeMenu));
  document.addEventListener('click', event => {
    if (nav.classList.contains('active') &&
        !event.target.closest('#mainNav') &&
        !event.target.closest('#menuToggle')) closeMenu();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav.classList.contains('active')) {
      closeMenu();
      toggle.focus();
    }
  });
});
