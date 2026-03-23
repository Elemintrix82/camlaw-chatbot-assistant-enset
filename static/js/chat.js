/**
 * CamLaw AI Assistant — Interface Chat
 * SSE Streaming + UI temps réel
 */

// ─── ÉTAT GLOBAL ─────────────────────────────────────────────────────────────
const state = {
  convId:    document.getElementById('conv-id')?.value || '',
  isLoading: false,
  sse:       null,
};

// ─── INIT ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', function () {
  const input = document.getElementById('message-input');
  if (input) {
    input.addEventListener('input', function () {
      updateSendBtn();
    });
    // Focus auto
    setTimeout(() => input.focus(), 100);
  }

  // Scroller vers le bas si messages existants
  scrollBottom();
  updateSendBtn();
});

// ─── ENVOI MESSAGE ────────────────────────────────────────────────────────────
function envoyerMessage() {
  const input   = document.getElementById('message-input');
  const domaine = document.getElementById('domaine-select')?.value || '';
  const query   = input?.value.trim();

  if (!query || state.isLoading) return;

  // Masquer écran de bienvenue
  const welcome = document.getElementById('welcome-screen');
  if (welcome) welcome.style.display = 'none';

  // Afficher message utilisateur
  ajouterMessageUser(query);

  // Vider le champ
  input.value = '';
  autoResize(input);
  updateSendBtn();

  // Afficher skeleton
  afficherSkeleton(true);
  setStatus('Recherche dans les textes juridiques...', true);

  // SSE Streaming
  const params = new URLSearchParams({
    query:  query,
    conv_id: state.convId || '',
    domaine: domaine,
  });

  const url  = `/api/chat/stream/?${params.toString()}`;
  state.sse  = new EventSource(url);
  state.isLoading = true;
  updateSendBtn();

  let botMsgEl  = null;
  let texteAccum = '';

  state.sse.onmessage = function (e) {
    const data = JSON.parse(e.data);

    if (data.erreur) {
      afficherSkeleton(false);
      ajouterMessageBot(data.erreur, {}, 0, []);
      state.sse.close();
      state.isLoading = false;
      updateSendBtn();
      setStatus('Prêt', false);
      return;
    }

    if (!data.done) {
      // Streaming token par token
      afficherSkeleton(false);
      if (!botMsgEl) {
        botMsgEl = creerBulleBotVide();
      }
      texteAccum += data.token || '';
      mettreAJourTexteBot(botMsgEl, texteAccum);
      scrollBottom();
    } else {
      // Fin du streaming
      state.sse.close();
      state.isLoading = false;

      // Mettre à jour conv_id
      if (data.conv_id) {
        state.convId = data.conv_id;
        document.getElementById('conv-id').value = data.conv_id;
      }

      // Ajouter les métadonnées (références, sources, confiance)
      if (botMsgEl) {
        ajouterMetadonnees(botMsgEl, data);
      }

      setStatus('Prêt', false);
      updateSendBtn();
      scrollBottom();
    }
  };

  state.sse.onerror = function () {
    state.sse.close();
    state.isLoading = false;
    afficherSkeleton(false);
    if (!botMsgEl) {
      ajouterMessageBot(
        "Je suis désolé, une erreur de connexion est survenue. Veuillez réessayer.",
        {}, 0, []
      );
    }
    setStatus('Prêt', false);
    updateSendBtn();
  };
}

function envoyerSuggestion(question) {
  const input = document.getElementById('message-input');
  if (input) {
    input.value = question;
    autoResize(input);
    updateSendBtn();
  }
  envoyerMessage();
}

// ─── CRÉATION ÉLÉMENTS UI ─────────────────────────────────────────────────────
function ajouterMessageUser(texte) {
  const list = document.getElementById('messages-list');
  const div  = document.createElement('div');
  div.className = 'flex justify-end gap-3 animate-fade-in';
  div.innerHTML = `
    <div class="max-w-[85%]">
      <div class="px-4 py-3 msg-user">
        <p class="text-sm leading-relaxed">${escapeHtml(texte)}</p>
      </div>
    </div>
    <div class="w-8 h-8 rounded-xl bg-[#1E3A5F] flex items-center justify-center flex-shrink-0 mt-1">
      <span class="text-white text-xs font-semibold">U</span>
    </div>
  `;
  list.appendChild(div);
  scrollBottom();
}

function creerBulleBotVide() {
  const list = document.getElementById('messages-list');
  const div  = document.createElement('div');
  div.className = 'flex justify-start gap-3 animate-fade-in';
  div.innerHTML = `
    <div class="w-8 h-8 rounded-xl bg-[#007A5E] flex items-center justify-center flex-shrink-0 mt-1">
      <i class="fa-solid fa-scale-balanced text-white text-xs"></i>
    </div>
    <div class="max-w-[85%] bot-wrapper">
      <div class="px-4 py-3 msg-bot dark:text-gray-100 text-gray-800 bot-content typing-cursor">
        <p class="text-sm leading-relaxed bot-text"></p>
      </div>
      <div class="meta-zone mt-2"></div>
    </div>
  `;
  list.appendChild(div);
  return div;
}

/**
 * Rendu Markdown minimal : **gras**, *italique*, `code`, • listes, ##/# titres, ---
 */
function renderMarkdown(texte) {
  // 1. Échapper le HTML d'abord
  let html = escapeHtml(texte);

  // 2. Titres ## Titre
  html = html.replace(/^###\s+(.+)$/gm, '<h3 class="font-bold text-sm mt-2 mb-0.5 dark:text-gray-100 text-gray-800">$1</h3>');
  html = html.replace(/^##\s+(.+)$/gm,  '<h2 class="font-bold text-sm mt-2 mb-0.5 dark:text-white text-gray-900">$1</h2>');
  html = html.replace(/^#\s+(.+)$/gm,   '<h1 class="font-bold text-base mt-2 mb-1 dark:text-white text-gray-900">$1</h1>');

  // 3. Gras **texte** et __texte__
  html = html.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-semibold dark:text-gray-100 text-gray-900">$1</strong>');
  html = html.replace(/__([^_]+)__/g,     '<strong class="font-semibold dark:text-gray-100 text-gray-900">$1</strong>');

  // 4. Italique *texte* et _texte_
  html = html.replace(/\*([^*\n]+)\*/g, '<em>$1</em>');
  html = html.replace(/_([^_\n]+)_/g,   '<em>$1</em>');

  // 5. Code inline `code`
  html = html.replace(/`([^`]+)`/g, '<code class="px-1 py-0.5 rounded text-xs font-mono dark:bg-gray-700 bg-gray-100 dark:text-green-300 text-green-700">$1</code>');

  // 6. Séparateur ---
  html = html.replace(/^---+$/gm, '<hr class="my-2 border-gray-600/30"/>');

  // 7. Listes à puce : lignes commençant par "• " ou "- " ou "* "
  html = html.replace(/^[•\-\*]\s+(.+)$/gm, '<li class="flex gap-1.5 text-sm leading-relaxed"><span class="text-[#007A5E] font-bold mt-0.5 flex-shrink-0">•</span><span>$1</span></li>');

  // 8. Entourer les groupes <li> dans un <ul>
  html = html.replace(/(<li[^>]*>[\s\S]*?<\/li>)(\s*<li[^>]*>[\s\S]*?<\/li>)*/g, '<ul class="space-y-1 my-1 ml-1">$&</ul>');

  // 9. Sauts de ligne → <br/> (sauf dans balises bloc)
  html = html.replace(/\n/g, '<br/>');

  return html;
}

function mettreAJourTexteBot(el, texte) {
  const p = el.querySelector('.bot-text');
  if (p) {
    p.innerHTML = renderMarkdown(texte);
  }
}

function ajouterMetadonnees(el, data) {
  const content = el.querySelector('.bot-content');
  if (content) content.classList.remove('typing-cursor');

  const metaZone = el.querySelector('.meta-zone');
  if (!metaZone) return;

  let html = '';

  // Références légales
  if (data.references && data.references.length > 0) {
    html += '<div class="mt-3 space-y-2">';
    data.references.forEach(ref => {
      html += `
        <div class="ref-card px-4 py-3 text-sm">
          <div class="flex items-center gap-2 mb-1">
            <i class="fa-solid fa-scroll text-[#FCD116] text-xs"></i>
            <span class="font-semibold dark:text-gray-200 text-gray-800 font-mono-jb text-xs">${escapeHtml((ref.texte || '').substring(0, 80))}</span>
          </div>
          ${ref.extrait ? `<p class="dark:text-gray-400 text-gray-500 text-xs italic line-clamp-2">${escapeHtml(ref.extrait)}</p>` : ''}
        </div>
      `;
    });
    html += '</div>';
  }

  // Métadonnées
  html += '<div class="flex items-center gap-3 mt-2 px-1">';

  // Barre de confiance
  if (data.confiance !== undefined) {
    const pct   = Math.round(data.confiance * 100);
    const color = pct >= 80 ? '#007A5E' : pct >= 50 ? '#D97706' : '#CE1126';
    html += `
      <div class="flex items-center gap-1.5">
        <div class="w-16 h-1 rounded-full overflow-hidden dark:bg-gray-700 bg-gray-200">
          <div class="h-full rounded-full transition-all" style="width: ${pct}%; background: ${color};"></div>
        </div>
        <span class="text-xs dark:text-gray-500 text-gray-400">${pct}% confiance</span>
      </div>
    `;
  }

  // Sources
  if (data.sources && data.sources.length > 0) {
    html += '<div class="flex gap-1 flex-wrap">';
    data.sources.forEach(src => {
      html += `<span class="text-xs px-2 py-0.5 rounded-full dark:bg-[#21262D] bg-gray-100 dark:text-gray-400 text-gray-500">
        <i class="fa-solid fa-file-lines mr-1 text-[#007A5E] text-[10px]"></i>${escapeHtml(src.substring(0, 25))}
      </span>`;
    });
    html += '</div>';
  }

  // Boutons feedback
  const msgId = data.msg_id || '';
  if (msgId) {
    html += `
      <div class="ml-auto flex gap-1" id="fb-${msgId}">
        <button onclick="envoyerFeedback(${msgId}, 'UTILE')" class="p-1 rounded hover:bg-green-500/20 text-xs dark:text-gray-600 text-gray-300 hover:text-green-400 transition-colors" title="Utile">
          <i class="fa-regular fa-thumbs-up"></i>
        </button>
        <button onclick="envoyerFeedback(${msgId}, 'PAS_UTILE')" class="p-1 rounded hover:bg-red-500/20 text-xs dark:text-gray-600 text-gray-300 hover:text-red-400 transition-colors" title="Pas utile">
          <i class="fa-regular fa-thumbs-down"></i>
        </button>
      </div>
    `;
  }

  html += '</div>';
  metaZone.innerHTML = html;
}

function ajouterMessageBot(texte, refs, confiance, sources) {
  const el = creerBulleBotVide();
  mettreAJourTexteBot(el, texte);
  ajouterMetadonnees(el, { references: refs || [], confiance, sources: sources || [] });
  return el;
}

// ─── UTILITAIRES UI ──────────────────────────────────────────────────────────
function afficherSkeleton(visible) {
  const sk = document.getElementById('skeleton-loader');
  if (sk) sk.classList.toggle('hidden', !visible);
}

function setStatus(text, loading) {
  const el = document.getElementById('status-text');
  if (el) el.textContent = text;
  const dot = el?.previousElementSibling;
  if (dot) {
    dot.className = `w-2 h-2 rounded-full ${loading ? 'bg-[#FCD116] animate-pulse' : 'bg-[#007A5E] animate-pulse'}`;
  }
}

function scrollBottom() {
  const container = document.getElementById('messages-container');
  if (container) {
    container.scrollTop = container.scrollHeight;
  }
}

function updateSendBtn() {
  const btn   = document.getElementById('send-btn');
  const input = document.getElementById('message-input');
  if (!btn || !input) return;
  btn.disabled = !input.value.trim() || state.isLoading;
}

function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 144) + 'px';
  updateSendBtn();
}

function handleKeydown(e) {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    // Ctrl+Entrée = envoyer
    e.preventDefault();
    envoyerMessage();
  } else if (e.key === 'Enter' && !e.shiftKey) {
    // Entrée seule = envoyer aussi (comportement chat classique)
    e.preventDefault();
    envoyerMessage();
  }
  // Shift+Entrée = nouvelle ligne (comportement par défaut)
}

// ─── FEEDBACK ────────────────────────────────────────────────────────────────
async function envoyerFeedback(msgId, valeur) {
  const el = document.getElementById(`fb-${msgId}`);
  if (el) {
    el.innerHTML = `<span class="text-xs ${valeur === 'UTILE' ? 'text-green-400' : 'text-red-400'}">
      <i class="fa-solid fa-check mr-1"></i>${valeur === 'UTILE' ? 'Merci !' : 'Noté'}
    </span>`;
  }
  try {
    await fetch('/api/chat/feedback/', {
      method:  'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCsrf()},
      body:    JSON.stringify({ msg_id: msgId, valeur }),
    });
  } catch (e) {
    console.warn('Feedback non envoyé:', e);
  }
}

// ─── HELPERS ─────────────────────────────────────────────────────────────────
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function getCsrf() {
  return document.cookie.match(/csrftoken=([^;]+)/)?.[1] || '';
}
