/**
 * CamLaw AI Assistant — Animations et effets UI
 */

// Intersection Observer pour animations au scroll
document.addEventListener('DOMContentLoaded', function () {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('animate-fade-in');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1 });

  document.querySelectorAll('.animate-on-scroll').forEach(el => {
    observer.observe(el);
  });

  // Auto-dismiss des messages flash
  setTimeout(() => {
    const container = document.getElementById('flash-container');
    if (container) {
      container.style.opacity = '0';
      container.style.transform = 'translateY(-10px)';
      container.style.transition = 'opacity 0.5s, transform 0.5s';
      setTimeout(() => container.remove(), 500);
    }
  }, 5000);
});

// Ripple effect sur les boutons
document.addEventListener('click', function (e) {
  const btn = e.target.closest('button, .btn-primary, a.btn');
  if (!btn) return;

  const ripple = document.createElement('span');
  const rect   = btn.getBoundingClientRect();
  const size   = Math.max(rect.width, rect.height);
  const x = e.clientX - rect.left - size / 2;
  const y = e.clientY - rect.top  - size / 2;

  Object.assign(ripple.style, {
    position: 'absolute',
    width:  size + 'px',
    height: size + 'px',
    left:   x + 'px',
    top:    y + 'px',
    borderRadius: '50%',
    background: 'rgba(255,255,255,0.15)',
    transform: 'scale(0)',
    animation: 'ripple-anim 0.5s linear',
    pointerEvents: 'none',
  });

  const prevPos = btn.style.position;
  btn.style.position = 'relative';
  btn.style.overflow = 'hidden';
  btn.appendChild(ripple);
  setTimeout(() => {
    ripple.remove();
    btn.style.position = prevPos;
  }, 600);
});

// Style animation ripple
const style = document.createElement('style');
style.textContent = `
  @keyframes ripple-anim {
    to { transform: scale(4); opacity: 0; }
  }
`;
document.head.appendChild(style);

// Smooth scroll vers l'ancre
document.querySelectorAll('a[href^="#"]').forEach(a => {
  a.addEventListener('click', e => {
    const id = a.getAttribute('href').slice(1);
    const el = document.getElementById(id);
    if (el) {
      e.preventDefault();
      el.scrollIntoView({ behavior: 'smooth' });
    }
  });
});
