'use strict';

const chatPrompts = [
  ['pos', 'Ventas', '¿Cuánto vendimos hoy?'],
  ['inventario', 'Inventario', '¿Qué insumos están bajo su mínimo?'],
  ['cocina', 'Cocina', '¿Qué pedidos están demorados?'],
  ['reportes', 'Productos', '¿Qué productos fueron los más vendidos esta semana?'],
  ['productos', 'Reposición', '¿Cuánto queso conviene preparar para los próximos siete días?'],
  ['ia', 'Pronóstico', '¿Qué tan confiable es el pronóstico?'],
];
const chatStorageKey = 'paladar.chat.v1';
let chatSession = null;

function resetChatSession() {
  if (chatSession) {
    chatSession.requests.forEach(request => request.abort());
    chatSession = null;
  }
  try { sessionStorage.removeItem(chatStorageKey); } catch {}
}

function newThread() {
  return { id: uid(), turns: [], draft: '', report: '' };
}

function currentChatSession() {
  if (chatSession?.identity === ME) return chatSession;
  const owner = ME.username + '/' + ME.role;
  let threads;
  let current;
  try {
    const saved = JSON.parse(sessionStorage.getItem(chatStorageKey));
    if (saved?.owner === owner && Array.isArray(saved.threads)) {
      threads = saved.threads.filter(t => typeof t.id === 'string' && Array.isArray(t.turns));
      current = saved.current;
      for (const thread of threads) {
        for (const turn of thread.turns) {
          if (turn.status === 'pending') { turn.status = 'error'; turn.error = 'Se interrumpió la consulta al recargar.'; }
        }
      }
    }
  } catch {}
  if (!threads?.length) threads = [newThread()];
  chatSession = { identity: ME, owner, threads, current: threads.some(t => t.id === current) ? current : threads[0].id, requests: new Map() };
  return chatSession;
}

function saveChats(session) {
  if (session !== chatSession) return;
  const { owner, threads, current } = session;
  try { sessionStorage.setItem(chatStorageKey, JSON.stringify({ owner, threads, current })); } catch {}
}

function contextualQuestion(thread, question) {
  const followup = question.trim().match(/^¿?(?:y\s+)?(?:el |la |los )?(hoy|ayer|anteayer|esta semana|semana pasada|este mes|mes pasado|[úu]ltimos (?:7|siete) días)\??$/iu);
  return thread.report && followup ? thread.report + ' ' + followup[1] : question;
}

V.asistente = function (compact = false) {
  const session = currentChatSession();
  const thread = () => session.threads.find(t => t.id === session.current);
  const root = el('section', { class: 'inkaChat' + (compact ? ' compactChat' : ''), 'aria-label': 'Chat de operaciones' });
  const historyPanel = el('div', { class: 'chatHistory', hidden: true });
  const historyButton = tool('Historial', () => {
    historyPanel.hidden = !historyPanel.hidden;
    historyButton.setAttribute('aria-expanded', String(!historyPanel.hidden));
    if (!historyPanel.hidden) renderHistory();
  });
  historyButton.setAttribute('aria-expanded', 'false');
  const add = tool('+ Nuevo chat', () => {
    if (thread().turns.length || thread().draft) {
      const next = newThread();
      session.threads.unshift(next);
      session.current = next.id;
    }
    historyPanel.hidden = true;
    historyButton.setAttribute('aria-expanded', 'false');
    saveChats(session);
    render();
    input.focus();
  });
  const header = el('header', { class: 'chatBar' },
    el('div', { class: 'chatIdentity' }, el('span', { class: 'chatMark' }, icon('spark')),
      el('div', {}, el('strong', {}, 'Paladar Inka'), el('small', {}, 'Asistente de operaciones'))),
    el('div', { class: 'chatBarActions' }, historyButton, add));
  const stream = el('div', { class: 'chatStream', role: 'log', 'aria-live': 'polite', 'aria-relevant': 'additions text', tabindex: '0' });
  const input = el('textarea', { rows: 1, maxlength: 300, 'aria-label': 'Pregunta', placeholder: 'Escribe tu pregunta…' });
  const submit = el('button', { type: 'submit', class: 'chatSend', 'aria-label': 'Enviar mensaje', title: 'Enviar mensaje' }, '↑');
  const count = el('small', { class: 'chatCount' });
  const composer = el('form', { class: 'chatComposer' }, el('div', { class: 'chatInput' }, input, submit),
    el('div', { class: 'chatMeta' }, el('span', {}, 'Enter para enviar · Mayús + Enter para otra línea'), count));
  const forecast = compact ? tool('Abrir chat completo ↗', () => show('asistente')) : tool('Ver pronóstico ↗', () => show('ia'));
  const page = el('div', { class: 'chatPage' }, root, el('div', { class: 'chatLinks' }, forecast));

  function updateComposer() {
    submit.disabled = input.value.trim().length < 2 || session.requests.has(session.current);
    count.textContent = input.value.length + '/300';
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight || 44, 108) + 'px';
  }
  input.oninput = () => { thread().draft = input.value; saveChats(session); updateComposer(); };
  input.onkeydown = e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault();
      if (!submit.disabled) composer.requestSubmit();
    }
    if (e.key === 'Escape') { historyPanel.hidden = true; historyButton.setAttribute('aria-expanded', 'false'); }
  };
  composer.onsubmit = e => { e.preventDefault(); ask(input.value); };

  function renderHistory() {
    historyPanel.replaceChildren(el('h3', {}, 'Conversaciones de esta pestaña'),
      ...session.threads.map(t => {
        const button = tool(t.turns[0]?.question || 'Nuevo chat', () => {
          session.current = t.id;
          historyPanel.hidden = true;
          historyButton.setAttribute('aria-expanded', 'false');
          saveChats(session); render(); input.focus();
        });
        if (t.id === session.current) button.setAttribute('aria-current', 'true');
        return button;
      }));
  }
  function welcome() {
    return el('div', { class: 'chatWelcome' },
      el('div', { class: 'chatEmblem', 'aria-hidden': 'true' }, icon('spark')),
      el('h3', {}, '¿Qué quieres consultar?'),
      el('div', { class: 'chatIdeas' }, chatPrompts.map(([mark, label, question]) =>
        el('button', { type: 'button', class: 'chatIdea', 'aria-label': question, onclick: () => ask(question) },
          el('span', { class: 'ideaCategory' }, icon(mark), label), el('span', {}, question)))));
  }
  function row(turn, latest) {
    const time = new Date(turn.time).toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit' });
    const user = el('div', { class: 'chatUser' }, el('small', {}, 'Tú · ' + time), el('div', { class: 'bubble mine' }, turn.question));
    let body;
    if (turn.status === 'pending') {
      body = el('div', { class: 'chatWaiting', role: 'status' }, 'Consultando', el('span', { 'aria-hidden': 'true' }, ' ● ● ●'));
    } else if (turn.status === 'error') {
      body = el('div', { class: 'chatFailure' }, el('p', {}, turn.error), latest ? tool('Reintentar', () => ask(turn.question, turn)) : '');
    } else {
      body = el('div', { class: 'bubble reply' }, el('p', {}, turn.answer), el('small', { class: 'chatSource' }, turn.mode + ' · ' + turn.source));
    }
    return el('article', { class: 'chatTurn' }, user, el('div', { class: 'chatReply' }, el('span', { class: 'chatMiniMark' }, icon('spark')),
      el('div', {}, el('strong', {}, 'Paladar Inka'), body)));
  }
  function render() {
    const t = thread();
    stream.replaceChildren(...(t.turns.length ? t.turns.map((turn, i) => row(turn, i === t.turns.length - 1)) : [welcome()]));
    input.value = t.draft || '';
    updateComposer();
    if (!historyPanel.hidden) renderHistory();
    requestAnimationFrame(() => { stream.scrollTop = t.turns.length ? stream.scrollHeight : 0; });
  }
  async function ask(raw, retry) {
    const t = thread();
    const question = raw.trim();
    if (question.length < 2 || question.length > 300 || session.requests.has(t.id)) return;
    const turn = retry || { question, query: contextualQuestion(t, question), time: Date.now() };
    if (!retry) { t.turns.push(turn); if (t.draft.trim() === question) t.draft = ''; }
    turn.status = 'pending';
    const controller = new AbortController();
    session.requests.set(t.id, controller);
    saveChats(session); render();
    const timeout = setTimeout(() => controller.abort(), 30000);
    try {
      const result = await api('/ai/ask', { method: 'POST', body: { q: turn.query }, signal: controller.signal });
      if (typeof result?.respuesta !== 'string' || !result.respuesta.trim()) throw Error('Respuesta incompleta del servidor.');
      Object.assign(turn, { status: 'done', answer: result.respuesta, source: result.modulo || 'asistente', mode: result.modo || 'Consulta operativa' });
      t.report = result.consulta || (result.modulo === 'dashboard' ? 'Ventas' : '');
    } catch (error) {
      turn.status = 'error';
      turn.error = controller.signal.aborted ? 'La consulta tardó demasiado. Puedes reintentar.' :
        error instanceof TypeError ? 'Se perdió la conexión. Puedes reintentar cuando vuelva.' : error.message;
    } finally {
      clearTimeout(timeout);
      session.requests.delete(t.id);
      saveChats(session);
      if (session === chatSession && session.current === t.id) {
        document.querySelector('.inkaChat')?.refreshConversation?.();
      }
    }
  }
  root.refreshConversation = render;
  root.append(header, historyPanel, stream, composer);
  render();
  return page;
};
