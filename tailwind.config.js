/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './templates/**/*.html',
    './static/js/**/*.js',
    './camlaw_app/**/*.py',   // inclure forms.py et views.py
  ],
  safelist: [
    'input-field',            // classe composant utilisée par forms.py
    'btn-primary',
    'card-dark',
    'badge-domaine',
  ],
  theme: {
    extend: {
      colors: {
        'vert-cam':    '#007A5E',
        'rouge-cam':   '#CE1126',
        'jaune-cam':   '#FCD116',
        'or-justice':  '#B8860B',
        'bleu-ia':     '#1E3A5F',
        'bg-primary':  '#0D1117',
        'bg-card':     '#161B22',
        'bg-sidebar':  '#0D1117',
        'bg-input':    '#21262D',
        'text-primary':'#F0F6FC',
        'text-muted':  '#8B949E',
      },
      fontFamily: {
        'garamond': ['"Cormorant Garamond"', 'serif'],
        'source':   ['"Source Sans 3"', 'sans-serif'],
        'crimson':  ['"Crimson Pro"', 'serif'],
        'mono-jb':  ['"JetBrains Mono"', 'monospace'],
      },
      animation: {
        'fade-in':    'fadeIn 0.3s ease-in-out',
        'slide-up':   'slideUp 0.4s ease-out',
        'pulse-slow': 'pulse 2s cubic-bezier(0.4,0,0.6,1) infinite',
        'typing':     'typing 1.5s steps(3) infinite',
      },
      keyframes: {
        fadeIn:  { '0%': { opacity: '0' }, '100%': { opacity: '1' } },
        slideUp: { '0%': { transform: 'translateY(20px)', opacity: '0' }, '100%': { transform: 'translateY(0)', opacity: '1' } },
        typing:  { '0%,100%': { opacity: '1' }, '50%': { opacity: '0' } },
      },
      maxWidth: {
        'chat': '720px',
      },
    },
  },
  plugins: [],
}
